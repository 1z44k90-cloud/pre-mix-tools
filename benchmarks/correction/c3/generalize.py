"""python3 benchmarks/correction/c3/generalize.py /path/to/c1-frames"""
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'c2'))
import ablate as c2
from compare import commands, render


def cases():
    for amplitude, duration in [(40,.08),(-65,.18),(95,1.9),(-220,1.1),(340,.38),(155,.65)]:
        yield f'glide_{amplitude}', 'glide', 23, amplitude, duration
    yield 'interrupted','cut',23,120,.45
    yield 'approach_expressive','glide',28,-28,.28
    yield 'approach_corrective','correct',28,-28,.28
    for hz, depth in [(3,12),(6.5,40),(4,32)]:
        yield f'vibrato_{hz}', 'asym' if hz==4 else 'vib',17,(hz,depth),1.2
    yield 'detuned','hold',-33,0,.8
    yield 'abrupt','step',-22,199,.8
    yield 'alternation','mixed',23,0,1.


def stimulus(rate, kind, start, param, duration):
    n=round(.4*rate)
    m=round(duration*rate)
    end=n+m
    cents=np.full(end+round(.6*rate),float(start))
    sec=np.arange(m)/rate
    voice=np.ones(len(cents),bool)
    noise=np.zeros_like(voice)
    if kind in ('glide','correct','cut'):
        cents[n:end]+=param*np.arange(m)/m
        cents[end:]+=param
        if kind=='cut':
            voice[end:end+round(.15*rate)]=False
    elif kind in ('vib','asym'):
        hz,depth=param
        phase=(sec*hz)%1
        modulation=np.sin(2*np.pi*phase) if kind=='vib' else np.where(
            phase<.75,-1+2*phase/.75,1-2*(phase-.75)/.25)
        cents[n:end]+=depth*modulation
    elif kind=='step':
        cents[n:]+=param
    elif kind=='mixed':
        for a,b,noisy in [(0,.2,True),(.2,.4,False),(.6,.8,True),(.8,1,False)]:
            part=slice(n+round(a*rate),n+round(b*rate))
            voice[part]=False
            noise[part]=noisy
    dry,_=render(440*2**(cents/1200),voice,rate)
    dry[noise]=np.random.default_rng(3741).normal(0,.06,int(noise.sum()))
    return dry,cents,voice,noise,n,end


def age(labels):
    i=np.arange(len(labels))
    return i-np.maximum.accumulate(np.where(np.r_[True,labels[1:]!=labels[:-1]],i,0))


def evaluate(rate, kind, data, frames, method):
    dry,src,voice,noise,n,end=data
    ends=frames[:,0].astype(int)
    base='center80' if method=='protected80' else method
    v=np.array(commands(frames,rate,base))[:,1]
    original=c2.held(ends,v,len(src))
    flags=c2.protect(frames[:,1]) if method=='protected80' else np.zeros(len(v),bool)
    v[flags]=0
    cmd=c2.held(ends,v,len(src))
    active=c2.held(ends,flags,len(src)).astype(bool)
    ix=np.arange(len(src))
    gesture=(ix>=n)&(ix<end)
    glide=gesture & (kind in ('glide','cut'))
    vibrato=gesture & (kind in ('vib','asym'))
    stable=voice & ~glide & ~vibrato
    group=np.select([~voice & noise,~voice,glide,vibrato,ix<n,ix>=end],[0,1,2,3,4,5],6)
    elapsed=age(group)/rate
    interior=(elapsed>=.1)
    negative=~glide
    starts=active & ~np.r_[False,active[:-1]]
    wet=src+cmd
    # Sustained notes and corrective approach use their nearest nominal note.
    target=100*np.floor(src/100+.5)
    err=np.where(voice,wet-target,cmd)
    err[glide]=cmd[glide]
    if vibrato.any():
        err[vibrato]=wet[vibrato]-(src[vibrato]-17)
    act=np.flatnonzero(active & glide)
    lag=(act[0]-n)*1000/rate if act.size else None
    off=None
    if act.size:
        releases=np.flatnonzero(~active[end:])
        if releases.size: off=1000*releases[0]/rate
    # Measure each stable region individually; abrupt-note settling begins at its step.
    onset=n if kind=='step' else end
    if kind=='cut': onset+=round(.15*rate)
    last=np.flatnonzero(np.abs(err[onset:])>2)
    settle=1000*(last[-1]+1)/rate if last.size else 0.
    if last.size and last[-1]==len(err)-onset-1: settle=None
    ma=[]
    for g in np.unique(group[stable]):
        eligible=stable & (group==g) & (elapsed>=.2)
        if eligible.any(): ma.append(float(np.abs(err[eligible]).mean()))
    omitted=active & stable & interior & (abs(original)>2)
    stats=dict(gesture_rms=c2.rms(err[gesture]),with_exit_rms=c2.rms(err[n:end+round(.12*rate)]),
        activation_ms=lag, release_ms=off, missed_event=bool(glide.any() and not act.size),
        fn_fraction=float(np.mean(~active[glide])) if glide.any() else None,
        fp_openings=int(sum(starts & negative)), fp_interior=int(sum(starts & negative & interior)),
        fp_fraction=float(active[negative].mean()), omitted_ms=1000*sum(omitted)/rate,
        worst_hold_mae=max(ma),settled_ms=settle,
        max_jump_ct=float(max(abs(np.diff(np.r_[0.,v])))),
        max_ratio_jump=float(max(abs(np.diff(2**(np.r_[0.,v]/1200))))))
    gates=dict(hold=stats['worst_hold_mae']<=2,settled=settle is not None and settle<120,
        fp=not stats['fp_interior'],omission=not omitted.any(),finite=bool(np.isfinite(cmd).all()),
        unvoiced=bool(np.all(v[frames[:,1]==0]==0)),quiet=bool(np.all(cmd[~voice & interior]==0)))
    if glide.any():
        gates.update(glide=stats['gesture_rms']<=25,activation=lag is not None and lag<=80,
                     release=off is not None and off<=50)
    if vibrato.any():
        iv=vibrato & (elapsed>=.2)
        stats['vibrato_fraction']=float(np.ptp(wet[iv])/np.ptp(src[iv]))
        gates['vibrato']=.8<=stats['vibrato_fraction']<=1.2
    return dict(metrics=stats,failed=[k for k,v in gates.items() if not v])


def run(rate):
    result={}
    cache={}
    for name,kind,start,param,duration in cases():
        data=stimulus(rate,kind,start,param,duration)
        digest=hashlib.sha256(data[0].tobytes()).hexdigest()
        if digest not in cache: cache[digest]=c2.extract(data[0],rate)
        result[name]=dict(pcm_sha256=digest,methods={m:evaluate(rate,kind,data,cache[digest],m)
                 for m in ('instant','center80','protected80')})
    return result


if __name__=='__main__':
    print(json.dumps({r:run(r) for r in (44100,48000)},indent=2,allow_nan=False))
