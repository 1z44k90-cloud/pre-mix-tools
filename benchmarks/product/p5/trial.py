"""python trial.py /path/to/frames extracted_vocadito results.json"""
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy import ndimage
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'p3'))
import voice
import correct

FS = voice.FS


def trial(exe, src, clip=1, include_held=True):
    wav = src/f'Audio/vocadito_{clip}.wav'
    csv = src/f'Annotations/F0/vocadito_{clip}_f0.csv'
    fs, pcm = wavfile.read(wav)
    if fs != FS or pcm.dtype != np.int16 or pcm.ndim != 1:
        raise ValueError('Outside preregistered format')
    x = pcm.astype(float)/32768
    frames = np.loadtxt(io.BytesIO(subprocess.check_output([exe,str(fs)],input=x.tobytes())))
    ends = np.r_[0,frames[:,0].astype(int)]
    counts = np.diff(np.r_[ends,len(x)])
    good = np.r_[False,(frames[:,1]>0) & (frames[:,2]>=.85)]
    sustained = good & np.r_[False,good[:-1]]
    tail = ~sustained & np.r_[False,sustained[:-1]]
    ann = np.loadtxt(csv,delimiter=',')
    mid = (ann[1:,0]+ann[:-1,0])/2
    voiced = ann[np.searchsorted(mid,np.arange(len(x))/fs),1]>0
    centers = np.arange(voice.HALF+4,len(x)-voice.HALF-4,voice.HOP)
    ref = ann[np.searchsorted(mid,centers/fs),1]
    quiet = np.zeros(len(x),bool)
    for c in centers[ndimage.maximum_filter1d(ref,11)<=0]:
        quiet[c-220:c+220] = True
    dry_f, dry_p = voice.features(x,centers)[:2]
    midi = 69+12*np.log2(np.maximum(1,ref)/440)
    dev = 100*(np.floor(midi+.5)-midi)
    stable = ((ndimage.maximum_filter1d(midi,5)-ndimage.minimum_filter1d(midi,5)<=.15)
              & (ndimage.minimum_filter1d(ref,5)>0) & np.isfinite(dry_f))
    rows = {}
    frequencies = {}
    render = correct.render_delays
    for amount in (.5,1.):
        params = {}
        def capture(audio,ratio,span):
            params.update(ratio=ratio,span=span)
            return render(audio,ratio,span)
        with patch.object(correct,'render_delays',capture):
            baseline,_ = correct.process(x,fs,exe,set(range(12)),amount)
        # A/B/C share exactly the same wet PCM; only the output switch differs.
        ratio,span = params['ratio'],params['span']
        shift = abs(1200*np.log2(ratio))
        eligible = voiced & (shift>=8)
        wet = render(x,ratio,span)
        gates = [('A', np.r_[False,frames[:,1]>0]), ('B',good), ('C',sustained)]
        if include_held:
            gates.extend([('D',sustained|tail),('E',sustained|tail)])
        for name,frame_gate in gates:
            gate = np.repeat(frame_gate,counts) & (ratio!=1)
            ywet = wet
            if name in ('D','E'):
                # Change the reader command on the one held frame only.
                rr,ss = ratio.copy(),span.copy()
                for i in np.flatnonzero(tail):
                    region = slice(ends[i],ends[i]+counts[i])
                    rr[region] = ratio[ends[i]-1] if name=='D' else 1.
                    ss[region] = span[ends[i]-1]
                    gate[region] = ratio[ends[i]-1]!=1
                ywet = render(x,rr,ss)
            y = np.where(gate,ywet,x)
            if name=='A':
                assert np.array_equal(y,baseline)
            f,p = voice.features(y,centers)[:2]
            frequencies[name,amount] = f
            if amount==1:
                dropped = eligible & ~gate
                form = stable & np.isfinite(f) & np.isfinite(p).all(1) & np.isfinite(dry_p).all(1)
                res = y[quiet]-x[quiet]
                rows[name] = dict(residual_dbfs=float(voice.db(np.sqrt(np.mean(res**2)))),
                    eligible_ms=1000*eligible.sum()/fs, omitted_ms=1000*dropped.sum()/fs,
                    omitted_pct=100*dropped.sum()/eligible.sum() if eligible.any() else None,
                    omitted_order_cent_seconds=shift[dropped].sum()/fs,
                    max_step_fs=max(abs(np.diff(y))), f2_pairs=int(form.sum()),
                    f2_p95_pct=voice.percentile(abs(p[form,1]/dry_p[form,1]-1)*100,95))
            if amount==1 and name=='C':
                unity = np.where(gate,render(x,np.ones_like(x),span),x)
                controls = dict(dry_substitution_peak_fs=max(abs(np.where(gate,x,x)-x)),
                    unity_reader_residual_dbfs=float(voice.db(np.sqrt(np.mean((unity[quiet]-x[quiet])**2)))))
    common = stable & (abs(dev)>=15) & (abs(dev)<=45)
    for f in frequencies.values():
        common &= np.isfinite(f)
    for name,row in rows.items():
        row['intensity_ct'] = {}
        for a in (.5,1.):
            motion = 1200*np.log2(frequencies[name,a][common]/dry_f[common])
            row['intensity_ct'][a] = dict(abs_error_med=voice.percentile(abs(motion-a*dev[common]),50),
                signed_motion_med=voice.percentile(motion*np.sign(dev[common]),50))
    return dict(input_sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (wav,csv)},
                quiet_samples=int(quiet.sum()),common_frames=int(common.sum()),controls=controls,methods=rows)


if __name__=='__main__':
    Path(sys.argv[3]).write_text(json.dumps(trial(sys.argv[1],Path(sys.argv[2])),indent=2,allow_nan=False)+'\n')
