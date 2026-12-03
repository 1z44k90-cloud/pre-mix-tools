"""Run with the C4 frames adapter path and a WAV output directory."""
import json
from pathlib import Path
import sys

import numpy as np

from correct import process
sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'p1'))
from screen import f0,wav


def run(fs, exe, out):
    result={}
    for label,deviation,amount,diatonic,expected in [
        ('chromatic',32,1,False,0),('half',32,.5,False,16),('tolerance',5,1,False,5),
        ('diatonic',112,1,True,200),('dry',32,0,False,32)]:
        t=np.arange(fs*2)/fs
        freq=220*2**(deviation/1200)
        x=np.zeros_like(t)
        for k in range(1,17):
            x+=((.3+np.exp(-.5*((freq*k-750)/170)**2))/k)*np.sin(2*np.pi*k*freq*t)
        x*=.5/max(abs(x))*np.clip((t-.15)*100,0,1)*np.clip((1.85-t)*100,0,1)
        y,first=process(x,fs,exe,{0,2,4,5,7,9,11} if diatonic else set(range(12)),amount)
        z=y[round(.4*fs):round(1.6*fs)]
        goal=220*2**(expected/1200)
        err=1200*np.log2(f0(z,fs,goal)/goal)
        spread=np.ptp([10*np.log10(np.mean(v*v)) for v in np.array_split(z,24)])
        identity=np.array_equal(x,y)
        result[label]=dict(error_ct=err,rms_span_db=spread,first_voiced_after_onset_ms=1000*first/fs-150 if first else None,
          onset_difference_peak=float(max(abs((x-y)[round(.15*fs):round(.25*fs)]))),identity=identity,
          passed=bool(abs(err)<=5 and spread<=3 and np.isfinite(y).all() and len(y)==len(x) and (amount!=0 or identity)))
        if fs==44100:
            wav(out/(label+'-in.wav'),x,fs);wav(out/(label+'-out.wav'),y,fs)
    return result


if __name__=='__main__':
    out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True)
    print(json.dumps({fs:run(fs,sys.argv[1],out) for fs in (44100,48000)},indent=2))
