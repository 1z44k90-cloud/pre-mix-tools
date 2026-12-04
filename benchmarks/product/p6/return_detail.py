"""Supplementary diagnostics on the same frozen full-intensity tails."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from closure import FS, commands, grain_trace, psola


def inspect(src,clip):
    _,pcm=wavfile.read(src/f'Audio/vocadito_{clip}.wav')
    x=(pcm[:6*FS] if clip==1 else pcm).astype(float)/32768
    _,r,span=commands(x);g=r!=1
    w=np.ones(len(x));d=np.zeros(len(x));n=np.arange(len(x))
    y,_,_=psola(x,r,span,g,closure=w,read_offset=d)
    old,held,*_=grain_trace(x,r,span,g)
    dry=np.interp(n+d,n,x)
    pw=np.r_[1.,w[:-1]]
    pd=np.r_[0.,d[:-1]]
    dryheld=np.interp(n+pd,n,x)
    term=y-pw*held-(1-pw)*dryheld
    mixed=(w>0)&(w<1-1e-12)
    union=mixed|np.r_[False,mixed[:-1]]
    i=int(np.argmax(np.where(union,abs(term),0)))
    # Within the mix, separate weight change, wet geometry and dry-head travel.
    parts=[(w[i]-pw[i])*(old[i]-dry[i]),pw[i]*(old[i]-held[i]),(1-pw[i])*(dry[i]-dryheld[i])]
    assert abs(sum(parts)-term[i])<1e-10
    moving=mixed & np.r_[False,mixed[:-1]]
    speed=1+d-pd
    records=[]
    for l,e in np.flatnonzero(np.diff(np.r_[False,mixed,False])).reshape(-1,2):
        # Native bins only; no inference below 1/tail duration. Exclude bins >40 dB below peak power.
        if e-l<16: continue
        tap=np.hanning(e-l)
        wet=np.fft.rfft(tap*w[l:e]*old[l:e]);dc=np.fft.rfft(tap*(1-w[l:e])*dry[l:e])
        power=abs(wet)**2+abs(dc)**2
        ids=np.flatnonzero((power>max(1e-18,1e-4*max(power))) & (np.arange(len(power))>0))
        if not len(ids):continue
        vals=10*np.log10(np.maximum(1e-20,abs(wet[ids]+dc[ids])**2/power[ids]))
        j=int(np.argmin(vals))
        records.append(dict(start=int(l),resolution_hz=FS/(e-l),min_db=float(vals[j]),hz=float(ids[j]*FS/(e-l))))
    return dict(peak_sample=i,peak_time=i/FS,internal_fs=float(term[i]),weight_term=float(parts[0]),
        wet_geometry_term=float(parts[1]),dry_travel_term=float(parts[2]),
        consecutive_mixed_speed_range=[float(min(speed[moving])),float(max(speed[moving]))],
        reversing_samples=int(np.sum(moving & (speed<=0))),tail_bins=records)


if __name__=='__main__':
    src,out=map(Path,sys.argv[1:])
    out.write_text(json.dumps({k:inspect(src,k) for k in (1,31)},indent=2)+'\n')
