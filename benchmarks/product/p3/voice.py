"""python3 voice.py /path/to/frames /path/to/extracted/clip31 /path/to/output"""
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import linalg, ndimage, signal
from scipy.io import wavfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'p2'))
from correct import process, render_delays

FS=44100
HOP=441
HALF=1102
EPS=1e-12


def percentile(values, q):
    v=np.asarray(values)
    v=v[np.isfinite(v)]
    return float(np.percentile(v,q)) if len(v) else None


def db(x):
    return 20*np.log10(np.maximum(x,EPS))


def yin(x):
    # Fixed overlap for each lag, first CMND valley under threshold.
    w=len(x)//2
    a=x[:w]
    if np.mean(x*x)<1e-8: return np.nan
    corr=signal.correlate(x,a,mode='valid',method='fft')
    en=np.r_[0.,np.cumsum(x*x)]
    diff=np.maximum(0.,en[w:]-en[:len(corr)]+a@a-2*corr)
    cm=diff[1:]*np.arange(1,len(diff))/np.maximum(EPS,np.cumsum(diff[1:]))
    for k in range(FS//800,FS//60):
        if cm[k]<.15 and cm[k-1]>cm[k]<=cm[k+1]:
            offset=.5*(cm[k-1]-cm[k+1])/max(EPS,cm[k-1]-2*cm[k]+cm[k+1])
            return FS/(k+1+offset)
    return np.nan


def features(x, centers):
    # LPC pole frequencies at 11.025 kHz after pre-emphasis; no forced tracks.
    low=signal.lfilter([1.,-.97],[1.],signal.resample_poly(x,1,4))
    freqs=[]; poles=[]; env=[]; high=[];flux=[]; phases=[]
    last=None
    for c in centers:
        a=x[c-HALF:c+HALF]
        f=yin(a); freqs.append(f)
        win=a*np.hanning(len(a))
        bins=abs(np.fft.rfft(win))
        sm=ndimage.gaussian_filter1d(np.log(np.maximum(bins,1e-6)),10)
        band=sm[5:251]*20/np.log(10)
        env.append(band-np.mean(band))
        high.append(np.sqrt(np.sum(bins[150:401]**2)))
        norm=bins/max(EPS,np.linalg.norm(bins))
        flux.append(0. if last is None else np.linalg.norm(np.maximum(0.,norm-last)))
        last=norm
        phases.append(np.angle(win @ np.exp(-2j*np.pi*f*(np.arange(len(win))-HALF)/FS))
                      if np.isfinite(f) else np.nan)
        b=low[c//4-275:c//4+275]*np.hamming(550)
        ac=signal.correlate(b,b,mode='full',method='fft')[549:564]
        form=[np.nan,np.nan]
        if ac[0]>1e-8:
            ac[0]*=1.00001
            coef=linalg.solve_toeplitz(ac[:-1],-ac[1:])
            roots=np.roots(np.r_[1.,coef])
            freq=np.angle(roots)*FS/(8*np.pi)
            bw=-np.log(np.maximum(EPS,abs(roots)))*FS/(4*np.pi)
            candidates=np.sort(freq[(freq>220)&(freq<3800)&(bw>0)&(bw<450)])
            if len(candidates)>=2: form=candidates[:2]
        poles.append(form)
    return tuple(map(np.asarray,[freqs,poles,env,high,flux,phases]))


def render_commands(x,exe,ann):
    raw=subprocess.run([exe,str(FS)],input=x.tobytes(),stdout=subprocess.PIPE,check=True)
    frames=np.loadtxt(io.BytesIO(raw.stdout))
    ends=frames[:,0].astype(int)
    counts=np.diff(np.r_[0,ends,len(x)])
    voiced=np.repeat(np.r_[False,frames[:,1]>0],counts)
    spans=[]
    span=.02*FS
    for f in frames[:,1]:
        if f>0: span=4*FS/f
        spans.append(span)
    causal=np.repeat(np.r_[.02*FS,spans],counts)
    # Privileged reference ONLY, same causal voicing mask. Track is offline.
    samples=np.arange(len(x))
    apos=np.rint(ann[:,0]*FS).astype(int)
    labels=ann[np.clip(np.searchsorted(apos,samples+128,side='right')-1,0,len(apos)-1),1]
    privileged=np.where(labels>0,4*FS/np.maximum(1,labels),causal)
    waves={'dry':x}
    for name,ct,span in [('minus50',-50,causal),('plus50',50,causal),
                         ('plus100',100,causal),('annotated100',100,privileged)]:
        ratio=np.where(voiced,2**(ct/1200),1.)
        waves[name]=np.where(voiced,render_delays(x,ratio,span),x)
    for name,amount in [('zero',0),('half',.5),('full',1)]:
        waves[name],_=process(x,FS,exe,set(range(12)),amount)
    return waves


def analyze(exe,src,out):
    out.mkdir(parents=True,exist_ok=True)
    wav=src/'vocadito_31.wav'; csv=src/'vocadito_31_f0.csv'
    hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in (wav,csv)]
    assert hashes==['c3e68dddd4d6a6d34d135042f76ed74cf4b85208c2483a2d4a331d717af99356',
                    '33b5787525e86b1ef7851d8f4df257ece0c709315dd3ae18b83e7e05a42f3934']
    fs,pcm=wavfile.read(wav)
    assert fs==FS and pcm.dtype==np.int16 and pcm.ndim==1
    x=pcm.astype(float)/32768;ann=np.loadtxt(csv,delimiter=',')
    waves=render_commands(x,exe,ann)
    assert np.array_equal(x,waves['zero'])
    centers=np.arange(HALF+4,len(x)-HALF-4,HOP)
    t=centers/FS
    ref=ann[np.argmin(abs(t[:,None]-ann[:,0]),axis=1),1]
    data={k:features(y,centers) for k,y in waves.items() if k!='zero'}
    freq,poles,env,high,flux,phase=data['dry']
    midi=69+12*np.log2(np.maximum(1,ref)/440)
    dev=100*(np.floor(midi+.5)-midi)
    voiced=ref>0
    stable=(ndimage.maximum_filter1d(midi,5)-ndimage.minimum_filter1d(midi,5)<=.15)
    valid=voiced & np.isfinite(freq)
    stable &= valid & ndimage.minimum_filter1d(voiced.astype(int),5).astype(bool)
    common=stable & (abs(dev)>=15)&(abs(dev)<=45)&np.isfinite(data['half'][0])&np.isfinite(data['full'][0])
    unvoiced=~ndimage.maximum_filter1d(voiced.astype(int),11).astype(bool)
    quiet_samples=np.zeros(len(x),bool)
    for c in centers[unvoiced]: quiet_samples[c-HOP//2:c+HOP//2]=True
    notes=np.loadtxt(src/'vocadito_31_notesA1.csv',delimiter=',',ndmin=2)
    edges={k:np.min(abs(t[:,None]-v),axis=1)<=.04 for k,v in
           [('attack',notes[:,0]),('end',notes[:,0]+notes[:,2])]}
    edges['fricative_proxy']=unvoiced & (high>np.percentile(high[unvoiced],60))
    result={'n_centers':len(t),'stable':int(stable.sum()),'matched_intensity':int(common.sum()),
            'yin_annotated_pair_count':int(valid.sum()),'annotated_voiced_count':int(voiced.sum()),
            'dry_yin_annotation_abs_error_med_ct':percentile(abs(1200*np.log2(freq[valid]/ref[valid])),50),
            'zero_identity':True,'methods':{}}
    motion={}
    for name,(f,p,e,h,fl,ph) in data.items():
        y=waves[name]; shift=1200*np.log2(f/freq)
        fixed={'minus50':-50,'plus50':50,'plus100':100,'annotated100':100}
        desired=fixed.get(name,0)
        ok=stable & np.isfinite(f)
        envd=np.sqrt(np.mean((e-env)**2,axis=1))
        form_ok=ok & np.isfinite(p).all(axis=1) & np.isfinite(poles).all(axis=1)
        fd=abs(p[form_ok]/poles[form_ok]-1)*100
        res=y[quiet_samples]-x[quiet_samples]
        # Phase advance relative to the measured time-varying fundamental (wrapped radians).
        pe=np.angle(np.exp(1j*(np.diff(ph)-np.pi*(f[:-1]+f[1:])*HOP/FS)))
        pair=ok[1:] & ok[:-1]
        row=dict(finite=bool(np.isfinite(y).all()),same_length=len(y)==len(x),paired_stable=int(ok.sum()),
            formant_pairs=int(form_ok.sum()),formant_shift_p95_pct=[percentile(fd[:,i],95) for i in range(2)],
            envelope_med_db=percentile(envd[ok],50),non_tonal_residual_dbfs=float(db(np.sqrt(np.mean(res*res)))) if len(res) else None,
            max_delta_sample=float(max(abs(np.diff(y)))),phase_advance_abs_p95_rad=percentile(abs(pe[pair]),95),
            edges={k:dict(n=int(mask.sum()),high_band_delta_abs_med_db=percentile(abs(db(h)-db(high))[mask],50),
                          positive_flux_delta_abs_p95=percentile(abs(fl-flux)[mask],95)) for k,mask in edges.items()})
        if name in fixed:
            ae=abs(shift[ok]-desired)
            row.update(pitch_abs_med_ct=percentile(ae,50),pitch_abs_p95_ct=percentile(ae,95))
        if name in ('half','full','dry'):
            a={'half':.5,'full':1.,'dry':0.}[name]
            row['intensity_abs_med_ct']=percentile(abs(shift[common]-a*dev[common]),50)
            motion[name]=percentile(shift[common]*np.sign(dev[common]),50)
        result['methods'][name]=row
    result['signed_motion_toward_target_med_ct']=motion
    result['note_onsets_s']=notes[:,0].round(3).tolist()
    np.savez_compressed(out/'trajectories.npz',time=t,reference_hz=ref,stable=stable,
                        **{name:d[0] for name,d in data.items()})
    # Fixed-seed concealed order, replayable; preserve relative dynamics with constant gain.
    rng=np.random.default_rng(483905)
    order=rng.permutation(['dry','half','full'])
    rms=lambda y: np.sqrt(np.mean(y[np.abs(x)>.01]**2))
    scaled=[waves[k]*rms(x)/rms(waves[k]) for k in order]
    common_gain=min(1.,.94/max(np.max(abs(y)) for y in scaled))
    manifest={}
    for i,(k,y) in enumerate(zip(order,scaled)):
        label=f'V31-{chr(65+i)}'
        wavfile.write(out/(label+'.wav'),FS,np.rint(common_gain*y*32767).astype('<i2'))
        manifest[label]={'method':str(k),'gain':float(common_gain*rms(x)/rms(waves[k]))}
    (out/'REVELAR.json').write_text(json.dumps(manifest,indent=2))
    (out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False))
    return result


if __name__=='__main__':
    analyze(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]))
