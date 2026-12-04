"""P8. python return_path.py VOCADITO_ROOT OUTPUT_JSON"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.io import wavfile

from closure import commands, estimate, FS, grain_trace, psola, seams, voice


def pct(x,q):
    x=np.asarray(x)
    good=x[np.isfinite(x)]
    return float(np.percentile(good,q)) if len(good) else None


def measure(src,clip):
    fs,pcm=wavfile.read(src/f'Audio/vocadito_{clip}.wav')
    assert fs==FS
    x=(pcm[:6*fs] if clip==1 else pcm).astype(float)/32768
    n=np.arange(len(x))
    centers=np.arange(voice.HALF+4,len(x)-voice.HALF-4,voice.HOP)
    ann=np.loadtxt(src/f'Annotations/F0/vocadito_{clip}_f0.csv',delimiter=',')
    ref=ann[np.searchsorted((ann[1:,0]+ann[:-1,0])/2,centers/fs),1]
    midi=69+12*np.log2(np.maximum(1,ref)/440)
    dev=100*(np.floor(midi+.5)-midi)
    dry=voice.features(x,centers)
    stable=(ndimage.maximum_filter1d(midi,5)-ndimage.minimum_filter1d(midi,5)<=.15)&(ndimage.minimum_filter1d(ref,5)>0)&np.isfinite(dry[0])
    quiet=np.zeros(len(x),bool)
    for c in centers[ndimage.maximum_filter1d(ref,11)<=0]:quiet[c-220:c+220]=True
    common=stable&(abs(dev)>=15)&(abs(dev)<=45)
    motion={}; rows={}
    for a in (.5,1.):
        baseline,ratio,span=commands(x,a)
        g=ratio!=1
        w=np.ones(len(x));delta=np.zeros(len(x))
        y,off,_=psola(x,ratio,span,g,closure=w,read_offset=delta)
        old,held,den,*_=grain_trace(x,ratio,span,g)
        aligned=np.interp(n+delta,n,x)
        prev=lambda z:np.r_[z[0],z[:-1]]
        prevw=prev(w)
        p7=w*old+(1-w)*x
        np.testing.assert_allclose(y,w*old+(1-w)*aligned,rtol=0,atol=1e-12)
        mixed=(w>0)&(w<1-1e-12)
        assert np.array_equal(y[~mixed],p7[~mixed]) or np.max(abs(y[~mixed]-p7[~mixed]))<1e-12
        f,_,env,*_=voice.features(y,centers)
        prevf=np.array([voice.yin(p7[c-voice.HALF:c+voice.HALF]) for c in centers])
        common &= np.isfinite(f+prevf)
        for s in (baseline,old):
            common &= np.isfinite([voice.yin(s[c-voice.HALF:c+voice.HALF]) for c in centers])
        motion[a]=1200*np.log2(f/dry[0])
        row=dict(residual_dbfs=float(voice.db(np.sqrt(np.mean((y[quiet]-x[quiet])**2)))),quiet_n=int(quiet.sum()))
        if a==1:
            _,origoff,_=psola(x,ratio,span,g)
            _,diag=seams(aligned,old,y,w,held,origoff)
            # seams' original time derivative assumes an unwarped dry reference.
            # Recompute the instantaneous state-change term holding both clocks.
            term=y-(prevw*held+(1-prevw)*np.interp(n+prev(delta),n,x))
            p6term=old-held
            introduced=mixed|prev(mixed)
            new= introduced & (abs(p6term)<=.001) & (abs(term)>.001)
            rows_tail=[]
            speed=np.diff(n+delta,prepend=-1)
            for z in diag['tails']:
                l,r=z['start'],z['stop']
                # Exact alignment counterfactual (source offset frozen, no return).
                ww=w[l:r]; wet=old[l:r]
                match=np.interp(n[l:r]+origoff[l:r],n,x)
                ctrl=ww*wet+(1-ww)*match
                power=np.sum(ww*wet**2+(1-ww)*match**2)
                # Only count speed changes with a nonzero dry contribution.
                z.update(fixed_match_energy_db=float(10*np.log10(sum(ctrl**2)/power)),
                         first_offset=float(delta[l]),last_offset=float(delta[r-1]),
                         after_offset=float(delta[r]) if r<len(x) else None,
                         min_speed=float(min(speed[l:r])),max_speed=float(max(speed[l:r])),
                         return_internal_fs=float(term[r]) if r<len(x) else None)
                rows_tail.append(z)
            mask=ndimage.maximum_filter1d(mixed.astype(int),2*voice.HALF+1)[centers].astype(bool)
            drift=1200*np.log2(f[mask]/prevf[mask])
            valid=stable&np.isfinite(f)
            errors=[]
            for c in centers[stable]:
                d=round(c+off[c])
                if voice.HALF<=d<len(x)-voice.HALF:
                    errors.append(100*abs(estimate(y[c-voice.HALF:c+voice.HALF])[1]/
                                       estimate(x[d-voice.HALF:d+voice.HALF])[1]-1))
            row.update(tails=rows_tail,energy_p5_db=diag['energy_p5_db'],flagged_bands=diag['flagged_bands'],
                       new_over_samples=np.flatnonzero(new).tolist(),max_internal_changed=float(max(abs(term[introduced]))),
                       last_offset=float(delta[-1]),max_offset_outside_support=float(max(abs(delta[w==0]))) if np.any(w==0) else 0,
                       speed_p5_p95=[pct(speed[mixed],q) for q in (5,95)],
                       paired_tail_f0_total=int(mask.sum()),paired_tail_f0_n=int(np.isfinite(drift).sum()),
                       paired_tail_delta_p95_ct=pct(abs(drift),95),paired_tail_delta_max_ct=pct(abs(drift),100),
                       f2_p95_pct=pct(errors,95),f2_n=int(np.isfinite(errors).sum()),stable_n=int(stable.sum()),
                       envelope_db=float(np.median(np.sqrt(np.mean((env[valid]-dry[2][valid])**2,axis=1)))))
            if clip==1:row['events']={i:float(term[i]) for i in (43288,118275,138561,len(x)-1)}
        rows[a]=row
    for a,row in rows.items():
        row.update(intensity_n=int(common.sum()),intensity_error_ct=pct(abs(motion[a][common]-a*dev[common]),50),
                   signed_motion_ct=pct(motion[a][common]*np.sign(dev[common]),50))
    # Reuse the same NACF frame decisions that generated the spans.
    # For fixed commands the voicing gate comes from positive frame F0, not smoothed ratio.
    from clicks import autocorrelation
    ends=np.arange(round(.032*FS),len(x)+1,FS//100)
    voiced=np.repeat(np.r_[False,[autocorrelation(x[e-round(.032*FS):e],FS)[0] is not None for e in ends]],np.diff(np.r_[0,ends,len(x)]))
    for ct in (-50,50,100):
        rr=np.where(voiced,2**(ct/1200),1.)
        y,_,_=psola(x,rr,span,voiced,closure=np.ones(len(x)),read_offset=np.zeros(len(x)))
        f=np.array([voice.yin(y[c-voice.HALF:c+voice.HALF]) for c in centers[stable]])
        errors=abs(1200*np.log2(f/dry[0][stable])-ct)
        rows[str(ct)]=dict(n=int(np.isfinite(errors).sum()),median_ct=pct(errors,50),p95_ct=pct(errors,95))
    return rows


if __name__=='__main__':
    src,out=map(Path,sys.argv[1:])
    out.write_text(json.dumps({c:measure(src,c) for c in (1,31)},indent=2,allow_nan=False)+'\n')
