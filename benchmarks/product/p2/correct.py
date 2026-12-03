"""Product Lab mono offline controller and period-aligned variable-delay renderer."""
import argparse
import io
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/"p1"))
from screen import render_delays


def allowed_pitch(hz, mask, prior, hysteresis):
    midi = 69 + 12*np.log2(hz/440)
    octave = int(np.floor(midi/12))
    notes = [12*o+pc for o in range(octave-1,octave+2) for pc in mask]
    nearest = min(notes,key=lambda n:abs(n-midi))
    if prior is not None and abs(prior-midi)*100 <= abs(nearest-midi)*100 + hysteresis:
        nearest = prior
    return nearest, (nearest-midi)*100


def process(x, fs, detector, mask, amount=1., speed=25., tolerance=8., hysteresis=6.):
    if fs not in (44100,48000) or not mask or any(pc not in range(12) for pc in mask):
        raise ValueError("44.1/48 kHz mono and nonempty pitch-class mask required")
    if not (0<=amount<=1 and speed>=0 and tolerance>=0 and hysteresis>=0):
        raise ValueError("Invalid controls")
    if not len(x) or not np.isfinite(x).all(): raise ValueError("Invalid audio")
    raw=subprocess.run([detector,str(fs)],input=np.asarray(x,dtype=np.float64).tobytes(),
                       stdout=subprocess.PIPE,check=True).stdout
    frames=np.loadtxt(io.BytesIO(raw),ndmin=2) if raw.strip() else np.empty((0,3))
    positions=[0]; shifts=[0.]; spans=[.020*fs]
    prev=0; note=None; shift=0.; first=None
    for end,hz,_ in frames:
        end=int(end)
        if hz>0:
            if first is None: first=end
            note,error=allowed_pitch(hz,mask,note,hysteresis)
            target=amount*error if abs(error)>tolerance else 0.
            alpha=1. if speed==0 else -np.expm1(-(end-prev)*1000/(fs*speed))
            shift+=alpha*(target-shift)
            span=4*fs/hz
        else:
            note=None; shift=0.; span=spans[-1]
        positions.append(end); shifts.append(shift); spans.append(span); prev=end
    counts=np.diff(positions+[len(x)])
    cents=np.repeat(shifts,counts)
    span=np.repeat(spans,counts)
    ratio=2**(cents/1200)
    wet=render_delays(x,ratio,span)
    return np.where(cents==0,x,wet),first


def main():
    p=argparse.ArgumentParser()
    p.add_argument('detector');p.add_argument('input');p.add_argument('output')
    p.add_argument('--mask',default='0,1,2,3,4,5,6,7,8,9,10,11',help='pitch classes, C=0')
    p.add_argument('--root',type=int,default=0,help='transpose the mask by semitones')
    for name,default in [('amount',1.),('speed',25.),('tolerance',8.),('hysteresis',6.)]:
        p.add_argument('--'+name,type=float,default=default)
    a=p.parse_args()
    if Path(a.input).resolve()==Path(a.output).resolve(): p.error('Choose a separate output file')
    with wave.open(a.input,'rb') as f:
        if f.getsampwidth()!=2 or f.getnchannels()!=1: p.error('Expected PCM16 mono WAV')
        fs=f.getframerate();x=np.frombuffer(f.readframes(f.getnframes()),dtype='<i2')/32768
    mask={(int(pc)+a.root)%12 for pc in a.mask.split(',')}
    y,_=process(x,fs,a.detector,mask,a.amount,a.speed,a.tolerance,a.hysteresis)
    with wave.open(a.output,'wb') as f:
        f.setparams((1,2,fs,0,'NONE',''))
        f.writeframes(np.clip(np.rint(32768*y),-32768,32767).astype('<i2').tobytes())


if __name__=='__main__':
    main()
