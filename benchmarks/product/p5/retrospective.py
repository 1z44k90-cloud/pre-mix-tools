"""Usage: python retrospective.py FRAMES CORPUS_DIR OUTPUT_JSON"""
import io
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy import linalg, ndimage, signal
from scipy.io import wavfile
from trial import FS, correct, trial, voice


def pole_sets(x, centers):
    """Expose all P3 candidates before assigning ordinal labels."""
    low = signal.lfilter([1.,-.97],[1.],signal.resample_poly(x,1,4))
    for c in centers:
        b = low[c//4-275:c//4+275]*np.hamming(550)
        ac = signal.correlate(b,b,mode='full',method='fft')[549:564]
        if ac[0]<=1e-8:
            yield np.array([])
            continue
        ac[0] *= 1.00001
        roots = np.roots(np.r_[1.,linalg.solve_toeplitz(ac[:-1],-ac[1:])])
        f = np.angle(roots)*FS/(8*np.pi)
        bw = -np.log(np.maximum(voice.EPS,abs(roots)))*FS/(4*np.pi)
        yield np.sort(f[(f>220)&(f<3800)&(bw>0)&(bw<450)])


def diagnose(exe,src):
    fs,pcm = wavfile.read(src/'Audio/vocadito_1.wav')
    x = pcm.astype(float)/32768
    frames = np.loadtxt(io.BytesIO(subprocess.check_output([exe,str(fs)],input=x.tobytes())))
    counts = np.diff(np.r_[0,frames[:,0].astype(int),len(x)])
    good = np.r_[False,(frames[:,1]>0)&(frames[:,2]>=.85)]
    enabled = np.repeat(good & np.r_[False,good[:-1]],counts)
    params = {}
    renderer = correct.render_delays
    def capture(audio,ratio,span):
        wet = renderer(audio,ratio,span)
        params.update(wet=wet,span=span,ratio=ratio)
        return wet
    with patch.object(correct,'render_delays',capture):
        correct.process(x,fs,exe,set(range(12)),1.)
    enabled &= params['ratio']!=1
    y = np.where(enabled,params['wet'],x)
    delay = round(float(np.median(2+.5*params['span'][enabled])))
    padded = np.pad(x,(delay,0))
    centers = np.arange(voice.HALF+4,len(x)-voice.HALF-4,voice.HOP)
    ann = np.loadtxt(src/'Annotations/F0/vocadito_1_f0.csv',delimiter=',')
    ref = ann[np.searchsorted((ann[1:,0]+ann[:-1,0])/2,centers/fs),1]
    midi = 69+12*np.log2(np.maximum(1,ref)/440)
    centers = centers[(ndimage.maximum_filter1d(midi,5)-ndimage.minimum_filter1d(midi,5)<=.15)
                      & (ndimage.minimum_filter1d(ref,5)>0)]
    df,dp,de = voice.features(x,centers)[:3]
    wf,wp,we = voice.features(y,centers)[:3]
    ok = np.isfinite(df+wf+dp[:,1]+wp[:,1])
    centers = centers[ok]
    dry,wet = dp[ok,1],wp[ok,1]
    delta = 100*abs(wet/dry-1)
    env = np.sqrt(np.mean((we[ok]-de[ok])**2,axis=1))
    tail = delta>=np.percentile(delta,95)
    events = []
    for i,poles in zip(np.flatnonzero(tail),pole_sets(y,centers[tail])):
        assert np.isclose(poles[1],wet[i])
        nearest = int(np.argmin(abs(poles-dry[i])))
        events.append(dict(t_s=centers[i]/fs,dry_hz=dry[i],wet_hz=wet[i],
                           nearest_rank=nearest+1,nearest_hz=poles[nearest],
                           alternative_close=bool(nearest!=1 and abs(poles[nearest]/dry[i]-1)<=.1),
                           envelope_rms_db=env[i]))
    lagged = np.array([p[1] if len(p)>=2 else np.nan for p in pole_sets(padded[:len(x)],centers)])
    assert np.array_equal(padded[delay:],x)
    return dict(pairs=int(ok.sum()),p95_pct=float(np.percentile(delta,95)),events=events,
                other_rank_close=sum(e['alternative_close'] for e in events),
                median_envelope_db=float(np.median(env)),tail_median_envelope_db=float(np.median(env[tail])),
                delay_samples=delay,delay_pairs=int(np.isfinite(lagged).sum()),
                delay_only_p95_pct=float(np.nanpercentile(100*abs(lagged/dry-1),95)),
                delay_compensated_pct=0)


if __name__=='__main__':
    exe,src,out=sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])
    data={n:trial(exe,src,n,include_held=False) for n in (31,25)}
    data['F2']=diagnose(exe,src)
    out.write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
