"""Offline time-varying delay experiment. python3 screen.py output_directory"""
import json
import sys
import wave
from pathlib import Path

import numpy as np


def shift(x, cents, fs, span):
    ratio = 2 ** (np.broadcast_to(cents, x.shape) / 1200)
    if np.all(ratio == 1):
        return x.copy()
    return render_delays(x,ratio,np.broadcast_to(span,x.shape))


def render_delays(x, ratio, span):
    # Sample n uses past commands up to n-1. Negative positions have zero history.
    phase = np.r_[0., np.cumsum((1-ratio[:-1])/span[:-1])] % 1
    n = np.arange(len(x))
    out = np.zeros_like(x)
    for offset in (0., .5):
        p = (phase+offset) % 1
        pos = n-2-span*p
        out += np.sin(np.pi*p)**2 * np.interp(pos,n,x,left=0.)
    return out


def f0(x, fs, nominal):
    w = np.hanning(len(x))
    nfft = 8*len(x)
    amp = np.log(np.maximum(abs(np.fft.rfft(w*x,nfft)),1e-15))
    lo,hi = (int(nfft*nominal*s/fs) for s in (.8,1.2))
    k = lo + np.argmax(amp[lo:hi+1])
    a,b,c = amp[k-1:k+2]
    return (k + .5*(a-c)/(a-2*b+c))*fs/nfft


def wav(path, x, fs):
    with wave.open(str(path),'wb') as f:
        f.setparams((1,2,fs,0,'NONE',''))
        assert max(abs(x)) < 1
        f.writeframes(np.rint(x*32767).astype('<i2').tobytes())


def run(out,fs):
    t=np.arange(2*fs)/fs
    x=np.zeros(len(t))
    for k in range(1,22):
        hz=220*k
        gain=(.3+np.exp(-.5*((hz-750)/170)**2)+.8*np.exp(-.5*((hz-2200)/220)**2))/k
        x+=gain*np.sin(2*np.pi*hz*t)
    x*=.5/max(abs(x))*np.clip((t-.1)*100,0,1)*np.clip((1.9-t)*100,0,1)
    if fs==44100: wav(out/'01-seco.wav',x,fs)
    rows={}
    for label,span in [('A',fs*.020),('B',fs*4/220)]:
        row={}
        for name,ct in [('unidad',0.),('menos100',-100.),('mas100',100.),('rampa',np.clip((t-.5)*100-50,-50,50))]:
            y=shift(x,ct,fs,span)
            m=dict(finite=bool(np.isfinite(y).all()),same_length=len(y)==len(x))
            if name=='unidad': m['identity']=np.array_equal(x,y)
            elif name=='rampa':
                errors=[]
                for center in (.6,.8,1.,1.2,1.4):
                    k=round(center*fs); half=round(.05*fs)
                    errors.append(1200*np.log2(f0(y[k-half:k+half],fs,220)/220)-ct[k])
                m['ramp_rms_ct']=float(np.sqrt(np.mean(np.square(errors))))
            else:
                goal=220*2**(ct/1200)
                z=y[round(.4*fs):round(1.6*fs)]
                m['error_ct']=float(1200*np.log2(f0(z,fs,goal)/goal))
                slices=np.array_split(z,24)
                m['rms_span_db']=float(np.ptp([10*np.log10(np.mean(a*a)) for a in slices]))
                impulse=np.zeros(fs); impulse[0]=1.
                nz=np.flatnonzero(abs(shift(impulse,ct,fs,span))>1e-9)
                m['first_impulse_ms']=float(nz[0]*1000/fs) if nz.size else None
            if fs==44100 and name!='unidad': wav(out/f'{label}-{name}.wav',y,fs)
            m['pass']=bool(m['finite'] and m['same_length'] and m.get('identity',True) and
                           abs(m.get('error_ct',0))<=5 and m.get('rms_span_db',0)<=3 and m.get('ramp_rms_ct',0)<=10)
            row[name]=m
        rows[label]=dict(max_read_delay_ms=(span+2)*1000/fs,cases=row)
    return rows


if __name__=='__main__':
    out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
    print(json.dumps({r:run(out,r) for r in (44100,48000)},indent=2,allow_nan=False))
