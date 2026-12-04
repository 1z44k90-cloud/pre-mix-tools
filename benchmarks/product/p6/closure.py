"""python closure.py VOCADITO_ROOT OUTPUT_DIR"""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.io import wavfile
from clicks import commands, grain_trace
from compare import FS, correct, estimate, psola, voice


def write_wav(path,x):
    assert max(abs(x))<1
    wavfile.write(path,FS,np.rint(32767*x).astype('<i2'))


def seams(x,old,new,w,held,off):
    prev=np.r_[1.,w[:-1]]
    internal=new-(prev*held+(1-prev)*x)
    changed=(w<1-1e-12)|(prev<1-1e-12)
    # Include each continuous interval with genuinely mixed sources.
    mixed=(w>1e-12)&(w<1-1e-12)
    intervals=np.flatnonzero(np.diff(np.r_[False,mixed,False])).reshape(-1,2)
    rows=[]
    for l,r in intervals:
        a,b,t=x[l:r],old[l:r],w[l:r]
        power=np.sum((1-t)*a*a+t*b*b)
        if power<1e-12: continue
        wet=np.fft.rfft(t*b,n=max(512,len(t)))
        dry=np.fft.rfft((1-t)*a,n=max(512,len(t)))
        freq=np.fft.rfftfreq(max(512,len(t)),1/FS)
        bands=[]
        for lo,hi in [(0,500),(500,1500),(1500,4000),(4000,12000),(12000,22051)]:
            sel=(freq>=lo)&(freq<hi)
            incoherent=sum(abs(wet[sel])**2+abs(dry[sel])**2)
            if incoherent>1e-4*sum(abs(wet)**2+abs(dry)**2):
                bands.append([lo,hi,float(10*np.log10(max(1e-20,sum(abs(wet[sel]+dry[sel])**2)/incoherent)))])
        rows.append(dict(start=int(l),stop=int(r),energy_db=float(10*np.log10(max(1e-20,sum(new[l:r]**2)/power))),
                         coherence=float(a@b/max(1e-20,np.linalg.norm(a)*np.linalg.norm(b))),
                         offset_ms=float(np.mean(off[l:r])*1000/FS),bands=bands))
    oldterm=old-held
    introduced=changed & (abs(oldterm)<=.001) & (abs(internal)>.001)
    return internal,dict(tails=rows,energy_p5_db=float(np.percentile([r['energy_db'] for r in rows],5)),
        flagged_bands=sum(v[2]<-6 for r in rows for v in r['bands']),new_over_limit=int(introduced.sum()),
        new_over_samples=np.flatnonzero(introduced).tolist(),max_internal_full=float(max(abs(internal))),
        max_internal_changed=float(max(abs(internal[changed]))))


def run(src,out,clip):
    fs,pcm=wavfile.read(src/f'Audio/vocadito_{clip}.wav')
    assert fs==FS
    x=(pcm[:6*FS] if clip==1 else pcm).astype(float)/32768
    centers=np.arange(voice.HALF+4,len(x)-voice.HALF-4,voice.HOP)
    ann=np.loadtxt(src/f'Annotations/F0/vocadito_{clip}_f0.csv',delimiter=',')
    ref=ann[np.searchsorted((ann[1:,0]+ann[:-1,0])/2,centers/FS),1]
    midi=69+12*np.log2(np.maximum(1,ref)/440)
    dev=100*(np.floor(midi+.5)-midi)
    dry=voice.features(x,centers)
    stable=(ndimage.maximum_filter1d(midi,5)-ndimage.minimum_filter1d(midi,5)<=.15)&(ndimage.minimum_filter1d(ref,5)>0)&np.isfinite(dry[0])
    quiet=np.zeros(len(x),bool)
    for c in centers[ndimage.maximum_filter1d(ref,11)<=0]:quiet[c-220:c+220]=True
    common=stable&(abs(dev)>=15)&(abs(dev)<=45)
    shifts={}; results={}
    for a in (.5,1.):
        original,ratio,span=commands(x,a)
        g=ratio!=1
        w=np.ones(len(x))
        y,offset,_=psola(x,ratio,span,g,closure=w)
        old,held,den,*_=grain_trace(x,ratio,span,g)
        assert np.allclose(y,w*old+(1-w)*x,rtol=0,atol=1e-12)
        assert np.allclose(w*x+(1-w)*x,x,atol=1e-14,rtol=0)
        assert np.allclose(y[w==1],old[w==1],rtol=0,atol=1e-12)
        for name,s in [('A',original),('P6',old),('P7',y)]:
            f=np.array([voice.yin(s[c-voice.HALF:c+voice.HALF]) for c in centers])
            shifts[name,a]=1200*np.log2(f/dry[0])
            common &= np.isfinite(shifts[name,a])
        row=dict(residual_dbfs=float(voice.db(np.sqrt(np.mean((y[quiet]-x[quiet])**2)))),
                 quiet_samples=int(quiet.sum()))
        if a==1:
            _,baseoff,_=psola(x,ratio,span,g)
            internal,diag=seams(x,old,y,w,held,baseoff)
            row.update(diag)
            if clip==1:
                row['known']=[dict(sample=i,p6=float(old[i]-held[i]),p7=float(internal[i])) for i in (43288,118275,138561,len(x)-1)]
                active=abs(x)>.01
                waves={'01-Seco':x,'02-P6':old,'03-P7':y}
                gains={k:np.linalg.norm(x[active])/np.linalg.norm(s[active]) for k,s in waves.items()}
                head=min(1.,.94/max(max(abs(s))*gains[k] for k,s in waves.items()))
                row['listening_gains']={k:v*head for k,v in gains.items()}
                for k,s in waves.items(): write_wav(out/(k+'.wav'),s*head*gains[k])
            f,_,env,*_=voice.features(y,centers)
            ok=stable&np.isfinite(f)
            row['envelope_db']=float(np.median(np.sqrt(np.mean((env[ok]-dry[2][ok])**2,axis=1))))
            err=[]
            for c in centers[stable]:
                d=round(c+offset[c])
                if voice.HALF<=d<len(x)-voice.HALF:
                    f2=estimate(y[c-voice.HALF:c+voice.HALF])[1]
                    base=estimate(x[d-voice.HALF:d+voice.HALF])[1]
                    if np.isfinite(f2+base):err.append(100*abs(f2/base-1))
            row.update(f2_n=len(err),f2_total=int(stable.sum()),f2_p95_pct=float(np.percentile(err,95)))
        results[a]=row
    for a,row in results.items():
        m=shifts['P7',a][common]
        row.update(intensity_n=int(common.sum()),intensity_error_ct=float(np.median(abs(m-a*dev[common]))),
                   signed_motion_ct=float(np.median(m*np.sign(dev[common]))))
    return results


def demo(out):
    t=np.arange(2*FS)/FS
    g=440*2**(-2/12)
    x=sum(np.sin(2*np.pi*g*k*t)/k**1.4 for k in range(1,11))
    x*=.35*np.clip(t/.03,0,1)*np.clip((2-t)/.03,0,1)
    _,ratio,span=commands(x,1.,{9})
    y,_,_=psola(x,ratio,span,ratio!=1,closure=np.ones(len(x)))
    c=np.arange(FS//2,3*FS//2,441)
    hz=[float(np.nanmedian([voice.yin(s[i-voice.HALF:i+voice.HALF]) for i in c])) for s in (x,y)]
    assert abs(1200*np.log2(hz[1]/440))<10
    write_wav(out/'04-Demo-G4.wav',x);write_wav(out/'05-Demo-objetivo-A4.wav',y)
    return hz


if __name__=='__main__':
    src,out=map(Path,sys.argv[1:])
    out.mkdir(parents=True,exist_ok=True)
    result={i:run(src,out,i) for i in (1,31)}
    result['demo_hz']=demo(out)
    (out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
