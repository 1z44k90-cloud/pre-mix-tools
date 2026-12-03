"""P4 fixed-command pitch and transition controls. Same CLI as bypass.py."""
import io
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy import ndimage
from scipy.io import wavfile

from bypass import FS, aligned, correct, ramp, voice


def evaluate(exe, src, clip):
    _, pcm = wavfile.read(src / f'vocadito_{clip}.wav')
    x = pcm.astype(float)/32768
    raw = subprocess.check_output([exe,str(FS)],input=x.tobytes())
    frames = np.loadtxt(io.BytesIO(raw))
    ends = frames[:,0].astype(int)
    counts = np.diff(np.r_[0,ends,len(x)])
    gate = np.repeat(np.r_[False,frames[:,1]>0],counts)
    spans = [.020*FS]
    for hz in frames[:,1]:
        spans.append(4*FS/hz if hz>0 else spans[-1])
    span = np.repeat(spans,counts)
    w = ramp(gate)
    centers = np.arange(voice.HALF+4,len(x)-voice.HALF-4,voice.HOP)
    ann = np.loadtxt(src/f'vocadito_{clip}_f0.csv',delimiter=',')
    ref = ann[np.argmin(abs(centers[:,None]/FS-ann[:,0]),axis=1),1]
    midi = 69+12*np.log2(np.maximum(1,ref)/440)
    def frequencies(y):
        return np.array([voice.yin(y[c-voice.HALF:c+voice.HALF]) for c in centers])
    dry = frequencies(x)
    stable = ((ndimage.maximum_filter1d(midi,5)-ndimage.minimum_filter1d(midi,5)<=.15)
              & (ndimage.minimum_filter1d(ref,5)>0) & np.isfinite(dry))
    quiet = np.zeros(len(x),bool)
    for c in centers[ndimage.maximum_filter1d(ref,11)<=0]:
        quiet[c-220:c+220] = True
    result = {'quiet_nacf_voiced_samples':int(np.sum(quiet & gate)),
              'quiet_nacf_off_samples':int(np.sum(quiet & ~gate))}
    for ct in (-50,50,100):
        ratio = np.where(gate,2**(ct/1200),1.)
        legacy = np.where(gate,correct.render_delays(x,ratio,span),x)
        candidate = x+w*(aligned(x,ratio,span)-x)
        result[ct] = {}
        for name, y in [('original',legacy),('fade',candidate)]:
            ae = abs(1200*np.log2(frequencies(y)/dry)-ct)
            vals = ae[stable & np.isfinite(ae)]
            result[ct][name] = dict(n=len(vals),median_ct=float(np.median(vals)),
                                    p95_ct=float(np.percentile(vals,95)))
    return result


if __name__ == '__main__':
    exe, src, out = sys.argv[1],Path(sys.argv[2]),Path(sys.argv[3])
    result = {clip:evaluate(exe,src,clip) for clip in (31,25)}
    (out/'fixed.json').write_text(json.dumps(result,indent=2)+'\n')
