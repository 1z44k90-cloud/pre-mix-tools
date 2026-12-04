"""python compare.py FRAMES VOCADITO_ROOT OUTPUT (numpy/scipy)."""
import io
import json
import hashlib
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy import ndimage
from scipy.io import wavfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'formants'))
from heldout import FS, estimate, correct, voice
from voice_events import heads


def marks(x,start,end,period):
    # A mark becomes observable only after the right edge of its search.
    first_end=min(end,start+max(1,round(period[start])))
    p=start+int(np.argmax(x[start:first_end]))
    found=[p]
    waits=[first_end-1-p]
    while True:
        t=period[p]
        lo=p+max(1,round(.8*t))
        hi=p+max(2,round(1.2*t))+1
        if hi>end:
            break
        p=lo+int(np.argmax(x[lo:hi]))
        found.append(p)
        waits.append(hi-1-p)
    return np.asarray(found),waits


def psola(x,ratio,span,gate,supported=None,closure=None,read_offset=None):
    # Adapted from Sanna Wager's td_psola.py, see LICENSE-TD-PSOLA.
    y=x.copy()
    offset=np.zeros(len(x))
    active=gate & (ratio!=1)
    edges=np.flatnonzero(np.diff(np.r_[False,active,False]))
    waits=[]; lengths=[]; fallback=0; mark_count=0
    for start,end in edges.reshape(-1,2):
        peaks,lat=marks(x,start,end,span/4)
        waits.extend(lat); lengths.append(int(end-start)); mark_count+=len(peaks)
        if len(peaks)<3:
            fallback+=end-start
            continue
        dest=[int(peaks[0])]
        source=[]
        # Period comes from the measured separation of consecutive source marks.
        cursor=float(dest[0])
        while dest[-1]<=peaks[-1]:
            nearest=int(np.argmin(abs(peaks-dest[-1])))
            source.append(int(peaks[nearest]))
            j=min(nearest,len(peaks)-2)
            cursor+=(peaks[j+1]-peaks[j])/ratio[dest[-1]]
            dest.append(round(cursor))
        dest.pop()
        acc=np.zeros(end-start); den=np.zeros(end-start); moment=np.zeros(end-start)
        for j,(d,s) in enumerate(zip(dest,source)):
            left=min(d-dest[j-1] if j else d-start,s-start)
            right=min(dest[j+1]-d if j+1<len(dest) else end-d,end-s)
            # Upstream's complementary linear windows with boundary normalization.
            w=np.r_[np.linspace(0,1,left+1)[1:],np.linspace(1,0,right+1)[1:]]
            sl=slice(d-left-start,d+right-start)
            acc[sl]+=w*x[s-left:s+right]; den[sl]+=w; moment[sl]+=w*(s-d)
        valid=den>1e-12
        if supported is not None:
            supported[start:end]=valid
        y[start:end][valid]=acc[valid]/den[valid]
        offset[start:end][valid]=moment[valid]/den[valid]
        if closure is not None:
            # Complete the final grain's partition of unity on the content timeline.
            tail=slice(dest[-1]-start,None)
            weights=den[tail]
            assert np.all((weights>=0)&(weights<=1+1e-12))
            y[dest[-1]:end]=acc[tail]+(1-weights)*x[dest[-1]:end]
            offset[dest[-1]:end]=moment[tail]
            if read_offset is not None:
                # P8: the original time base is recovered inside this same tail.
                delta=(source[-1]-dest[-1])*weights**2*(3-2*weights)
                n=np.arange(dest[-1],end)
                pos=n+delta
                left=np.floor(pos).astype(int)
                assert left.min()>=0 and pos.max()<=len(x)-1
                frac=pos-left
                aligned=(1-frac)*x[left]+frac*x[np.minimum(left+1,len(x)-1)]
                y[n]=acc[tail]+(1-weights)*aligned
                offset[n]=moment[tail]+(1-weights)*delta
                read_offset[n]=delta
            closure[dest[-1]:end]=weights
        fallback+=int((~valid).sum())
    return y,offset,dict(marks=mark_count,search_after_mark_max_ms=max(waits,default=0)*1000/FS,
                         run_buffer_max_ms=max(lengths,default=0)*1000/FS,fallback_samples=int(fallback))


def main(exe,src,out,take31=False):
    out.mkdir(exist_ok=True,parents=True)
    clip=31 if take31 else 1
    rate,pcm=wavfile.read(src/f'Audio/vocadito_{clip}.wav')
    assert rate==FS and pcm.dtype==np.int16
    x=(pcm if take31 else pcm[:6*FS]).astype(float)/32768
    frames=np.loadtxt(io.BytesIO(subprocess.check_output([exe,str(FS)],input=x.tobytes())))
    gate=np.repeat(np.r_[False,frames[:,1]>0],np.diff(np.r_[0,frames[:,0].astype(int),len(x)]))
    centers=np.arange(voice.HALF+4,len(x)-voice.HALF-4,voice.HOP)
    ann=np.loadtxt(src/f'Annotations/F0/vocadito_{clip}_f0.csv',delimiter=',')
    ref=ann[np.searchsorted((ann[1:,0]+ann[:-1,0])/2,centers/FS),1]
    midi=69+12*np.log2(np.maximum(1,ref)/440)
    dev=100*(np.floor(midi+.5)-midi)
    dry=voice.features(x,centers)
    stable=(ndimage.maximum_filter1d(midi,5)-ndimage.minimum_filter1d(midi,5)<=.15)&(ndimage.minimum_filter1d(ref,5)>0)&np.isfinite(dry[0])
    quiet=np.zeros(len(x),bool)
    for c in centers[ndimage.maximum_filter1d(ref,11)<=0]:
        quiet[c-220:c+220]=True
    notes=np.loadtxt(src/f'Annotations/Notes/vocadito_{clip}_notesA1.csv',delimiter=',')
    masks={k:np.min(abs(centers[:,None]/FS-t),axis=1)<=.04 for k,t in
           [('attack',notes[:,0]),('end',notes[:,0]+notes[:,2])]}
    render=correct.render_delays
    def capture(audio,ratio,span):
        commands.update(ratio=ratio,span=span)
        return render(audio,ratio,span)
    shifts={}; rows={}; audio={'dry':x}
    def fit2(signal,c):
        return estimate(signal[c-voice.HALF:c+voice.HALF])[1]
    for label in ('half','full','-50','50','100'):
        if label in ('half','full'):
            commands={}
            with patch.object(correct,'render_delays',capture):
                original,_=correct.process(x,FS,exe,set(range(12)),.5 if label=='half' else 1.)
            ratio,span=commands['ratio'],commands['span']
        else:
            ratio=np.where(gate,2**(int(label)/1200),1.)
            original=np.where(gate,render(x,ratio,span),x)
        supported=np.zeros(len(x),bool) if take31 and label=='full' else None
        y,offset,info=psola(x,ratio,span,gate,supported)
        if supported is not None:
            order=abs(1200*np.log2(ratio))
            mid=(ann[1:,0]+ann[:-1,0])/2
            eligible=(ann[np.searchsorted(mid,np.arange(len(x))/FS),1]>0)&(order>=8)
            energy=np.r_[0.,np.cumsum(quiet*(original-x)**2)]
            start=int(np.argmax(energy[FS:]-energy[:-FS]))
            hotspot=np.zeros(len(x),bool)
            hotspot[start:start+FS]=quiet[start:start+FS]
            assert quiet.sum()==135080

        delays,w=heads(ratio,span)
        orig_off=np.where(gate & (ratio!=1),-np.sum(delays*w,axis=0),0)
        for method,signal,off in [('A',original,orig_off),('PSOLA',y,offset)]:
            f,_,env,high,flux,phase=voice.features(signal,centers)
            shift=1200*np.log2(f/dry[0]); shifts[method,label]=shift
            valid=stable & np.isfinite(shift)
            row=dict(pitch_pairs=int(valid.sum()),stable_total=int(stable.sum()),
                     residual_dbfs=float(voice.db(np.sqrt(np.mean((signal[quiet]-x[quiet])**2)))),
                     command_sha256=hashlib.sha256(ratio.tobytes()).hexdigest())
            if label not in ('half','full'):
                err=abs(shift[valid]-int(label))
                row.update(pitch_med_ct=float(np.median(err)),pitch_p95_ct=float(np.percentile(err,95)))
            if label=='full':
                if supported is not None:
                    dropped=eligible & ~(gate if method=='A' else supported)
                    row.update(eligible_samples=int(eligible.sum()),omitted_samples=int(dropped.sum()),
                        omitted_ms=float(dropped.sum()*1000/FS),omitted_pct=float(100*dropped.sum()/eligible.sum()),
                        omitted_cent_seconds=float(order[dropped].sum()/FS),
                        quiet_samples=int(quiet.sum()),hotspot_start=start,hotspot_quiet=int(hotspot.sum()),
                        hotspot_dbfs=float(voice.db(np.sqrt(np.mean((signal[hotspot]-x[hotspot])**2)))))
                audio[method]=signal
                pair=[]
                for c in centers[stable]:
                    aligned=int(round(c+off[c]))
                    if not voice.HALF<=aligned<len(x)-voice.HALF:
                        pair.append([None,None,None]);continue
                    vals=[fit2(signal,c),fit2(x,c),fit2(x,aligned)]
                    pair.append([float(v) if np.isfinite(v) else None for v in vals])
                pairs=np.array(pair,float)
                row['f2_hz_wet_dry_aligned']=pair
                for j,key in [(1,'raw'),(2,'aligned')]:
                    q=100*abs(pairs[:,0]/pairs[:,j]-1)
                    row['f2_'+key]=dict(n=int(np.isfinite(q).sum()),p95_pct=float(np.nanpercentile(q,95)))
                row.update(stable_centers=centers[stable].tolist(),source_offset_ms=np.percentile(off[centers[stable]]*1000/FS,[0,50,100]).tolist(),
                    envelope_med_db=float(np.median(np.sqrt(np.mean((env[valid]-dry[2][valid])**2,axis=1)))),
                    max_step_fs=float(max(abs(np.diff(signal)))),dry_max_step_fs=float(max(abs(np.diff(x)))),
                    phase_advance_p95_rad=voice.percentile(abs(np.angle(np.exp(1j*(np.diff(phase)-np.pi*(f[:-1]+f[1:])*voice.HOP/FS))))[valid[:-1]&valid[1:]],95),
                    edges={k:dict(n=int(m.sum()),high_delta_med_db=float(np.median(abs(voice.db(high[m])-voice.db(dry[3][m])))),
                        flux_delta_p95=float(np.percentile(abs(flux[m]-dry[4][m]),95))) for k,m in masks.items()})
                if method=='PSOLA':row.update(info)
            rows[method+'_'+label]=row
    common=stable & (abs(dev)>=15)&(abs(dev)<=45)
    for method in ('A','PSOLA'):
        for l in ('half','full'):common &= np.isfinite(shifts[method,l])
    for method in ('A','PSOLA'):
        for l,a in [('half',.5),('full',1.)]:
            m=shifts[method,l][common]
            if take31:
                rows[method+'_'+l]['toward_target_le_2ct']=int(np.sum(m*np.sign(dev[common])<=2))
            rows[method+'_'+l].update(intensity_n=len(m),intensity_error_ct=float(np.median(abs(m-a*dev[common]))),
                                     signed_motion_ct=float(np.median(m*np.sign(dev[common]))))
    unity,_,_=psola(x,np.ones_like(x),span,gate)
    assert np.array_equal(unity,x)
    if take31:
        assert abs(rows['A_full']['residual_dbfs']+42.011873465730545)<1e-8
        (out/'take31.json').write_text(json.dumps(rows,indent=2,allow_nan=False))
        return
    active=abs(x)>.01
    gain={k:np.sqrt(np.mean(x[active]**2)/np.mean(v[active]**2)) for k,v in audio.items()}
    headroom=min(1.,.94/max(np.max(abs(v))*gain[k] for k,v in audio.items()))
    key={}
    for i,k in enumerate(np.random.default_rng(2206).permutation(list(audio))):
        name=f'P6-{i+1}.wav'; g=gain[k]*headroom
        wavfile.write(out/name,FS,np.rint(audio[k]*g*32767).astype('<i2'))
        key[name]=dict(method=str(k),gain=g)
    (out/'CLAVE.json').write_text(json.dumps(key,indent=2))
    (out/'results.json').write_text(json.dumps(rows,indent=2,allow_nan=False))
if __name__=='__main__':
    main(sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3]),take31=sys.argv[4:]==["--take31"])
