"""Offline C4. Usage: python3 experiment.py development|evaluation /path/to/frames."""
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'c2'))
import ablate as c2
import compare as c1


def generate(rate, split, family, variant, rng):
    sign = [1, -1][variant]
    target = sign * [200, 0, 200][family]  # Score in cents relative to A4.
    if target < 0:
        target = -100
    bias = sign*rng.uniform(15, 29)
    dur = rng.uniform(.65, 1.1)
    n, m = round(.45*rate), round(dur*rate)
    end = n+m
    src = np.full(end+round(.65*rate),bias)
    score = np.zeros(len(src))
    score[n:] = target
    src[end:] = target-bias
    t = np.arange(m)/rate
    u = np.arange(m)/m
    voice = np.ones(len(src),bool)
    voice[:round(.1*rate)] = False
    if family == 0:
        curve = (np.interp(u,[0,.42,1],[0,.18,1]) if split=='development'
                 else (np.tanh(5*(u-.5))-np.tanh(-2.5))/(2*np.tanh(2.5)))
        src[n:end] = bias+(target-2*bias)*curve
    elif family == 1:
        hz, depth = rng.uniform(3.1,5), rng.uniform(19,39)
        phase = hz*t+.65*t*t
        if split=='development':
            modulation=np.sin(2*np.pi*phase)
        else:
            cycle=(hz*t)%1
            modulation=(.4+.6*u)*np.where(cycle<.68,-1+2*cycle/.68,1-2*(cycle-.68)/.32)
        src[n:end] = bias + depth*modulation
    elif split=='development':
        src[n:end]=target+bias*np.exp(-3*u)
    else:
        src[n:end]=bias+(target*.6-bias)*np.minimum(u/.55,1)
        voice[n+int(.55*m):n+int(.65*m)]=False
        src[n+int(.65*m):end]=target+bias
        score[n:n+int(.65*m)]=0
    return src, score, voice, n, end, bias


def observe(audio, rate, exe):
    z=subprocess.run([exe,str(rate)],input=audio.tobytes(),stdout=subprocess.PIPE,check=True)
    return np.loadtxt(io.BytesIO(z.stdout))


def policy(frames, rate, scale=False, notes=None, cues=None):
    # No timestamps other than availability. All histories use past observations only.
    history=[]
    center=anchor=None
    gain=1.
    values=[]
    decisions=[]
    for i,(end,hz,periodicity) in enumerate(frames):
        if hz<=0:
            center=anchor=None
            history.clear()
            gain=1.
            values.append(0.)
            decisions.append(False)
            continue
        x=1200*np.log2(hz/440)
        history=[p for p in history if end-p[0]<=.3*rate]
        history.append((end,x))
        y=np.array([p[1] for p in history])
        differences=np.diff(y)
        directions=np.sign(differences[abs(differences)>.6])
        reversals=np.count_nonzero(np.diff(directions))
        drift=y[-1]-y[0]
        travel=np.sum(abs(differences))
        center=x if center is None else center+.12*(x-center)
        if reversals>=2:
            center=.5*(max(y)+min(y))
        slide=(len(y)>=7 and abs(drift)>12 and abs(drift)>.85*travel and reversals==0)
        uncertain=abs(drift)>6 and reversals<2 and not slide
        strength=0. if slide else .5 if uncertain or periodicity<.8 else 1.
        note_set=range(-36,37)
        allowed=[100*k for k in note_set if not scale or k%12 in (0,2,4,5,7,9,11)]
        near=min(allowed,key=lambda a:abs(a-center))
        if anchor is None or abs(anchor-center)>abs(near-center)+8: anchor=near
        target=anchor if notes is None or not np.isfinite(notes[i]) else notes[i]
        if cues is not None and cues[i] in ('preserve','correct'):
            slide=cues[i]=='preserve'
            strength=0. if slide else 1.
        gain+=np.clip(strength-gain,-.25,.25)
        estimate=x if cues is not None and cues[i]=='correct' else center
        values.append(gain*np.clip(target-estimate,-240.,240.))
        decisions.append(slide)
    return np.array(values), np.array(decisions)


def metrics(rate,src,desired,voice,cmd,flags,need,n,end,vibrato,correct):
    i=np.arange(len(src)); gesture=(i>=n)&(i<end)
    err=np.where(voice,src+cmd-desired,cmd)
    stable=(i>=end+round(.2*rate))|((i>=round(.3*rate))&(i<n))
    opens=flags & ~np.r_[False,flags[:-1]]
    inside=(i>=n+.1*rate)&(i<end)
    # Skip first 100 ms of post-gesture segments in interior false-opening gate.
    neg_interior=inside|stable
    pos=np.flatnonzero(flags & need)
    lag=float(1000*(pos[0]-np.flatnonzero(need)[0])/rate) if pos.size else None
    last_pos=np.flatnonzero(need)
    off=None
    if last_pos.size and pos.size:
        boundary=last_pos[-1]+1
        release=np.flatnonzero(~flags[boundary:])
        if release.size: off=float(1000*release[0]/rate)
    bad=np.flatnonzero(abs(err[end:])>2)
    settle=(1000*(bad[-1]+1)/rate if bad.size else 0.) if abs(err[-1])<=2 else None
    omission=flags & ~need & (abs(desired-src)>2) & voice & inside
    good=np.flatnonzero((flags==need)&gesture&voice)
    vibmask=gesture&(i>=n+.2*rate)
    vib=float(np.ptp((src+cmd)[vibmask])/np.ptp(src[vibmask])) if vibrato else None
    stable_mae=max(np.mean(abs(err[stable&(i<n)])),np.mean(abs(err[stable&(i>=end)])))
    corr_mae=float(np.mean(abs(err[vibmask&voice]))) if correct else None
    rms=c2.rms(err[gesture])
    fp=int(sum(opens & ~need & neg_interior))
    gates=dict(stable=stable_mae<=2,settle=settle is not None and settle<120,
        finite=bool(np.isfinite(cmd).all()),fp=fp==0,omission=not omission.any())
    if last_pos.size:
        gates.update(glide=c2.rms(err[need])<=25,activation=lag is not None and lag<=80,
                     release=off is not None and off<=50)
    if vibrato:gates['vibrato']=.8<=vib<=1.2
    if correct:gates['correct']=corr_mae<=2
    return dict(gesture_rms_ct=rms,glide_rms_ct=c2.rms(err[need]) if need.any() else None,
        stable_mae_ct=stable_mae,correct_mae_ct=corr_mae,vibrato_fraction=vib,
        fp_openings_interior=fp,false_protection_ms=1000*sum(flags&~need)/rate,
        missed_event=bool(last_pos.size and not pos.size),fn_ms=1000*sum(need&~flags)/rate,
        omission_ms=1000*sum(omission)/rate,activation_ms=lag,release_ms=off,
        first_correct_class_ms=1000*(good[0]-n)/rate if good.size else None,settled_ms=settle,
        max_jump_ct=float(max(abs(np.diff(cmd)))),max_ratio_jump=float(max(abs(np.diff(2**(cmd/1200))))),
        failed=[k for k,v in gates.items() if not v])


def run(split,exe):
    config=json.loads((HERE/'split.json').read_text())[split]
    result={}
    for rate in (44100,48000):
        rng=np.random.default_rng(config['seed'])
        rows={}
        for family,name in enumerate(config['families']):
            for variant in range(2):
                src,score,voice,n,end,bias=generate(rate,split,family,variant,rng)
                dry,_=c1.render(440*2**(src/1200),voice,rate)
                frames=observe(dry,rate,exe)
                ends=frames[:,0].astype(int)
                at=np.minimum(ends,len(src)-1)
                i=np.arange(len(src))
                gest=(i>=n)&(i<end)
                for mode in (['preserve','correct'] if family==0 else ['default']):
                    need=gest.copy() if mode=='preserve' else np.zeros_like(gest)
                    if family==2 and split=='evaluation':
                        need=gest & (i<n+int(.55*(end-n)))
                    desired=score.copy()
                    desired[need]=src[need]
                    if family==1:desired[gest]=src[gest]-bias
                    cues=np.full(len(src),'correct',dtype='U8')
                    cues[need]='preserve'
                    if family==1:cues[gest]='natural'
                    observations=frames[:,:2]
                    cmds={}
                    for m in ('instant','center80','protected80'):
                        base='center80' if m=='protected80' else m
                        v=np.array(c1.commands(observations,rate,base))[:,1]
                        f=c2.protect(frames[:,1]) if m=='protected80' else np.zeros(len(v),bool)
                        v[f]=0
                        cmds[m]=(v,f)
                    cmds['A']=policy(frames,rate)
                    # Missing note on the initial hold exercises the scale-only fallback.
                    notes=np.where(i<n,np.nan,score)[at]
                    cmds['B']=policy(frames,rate,True,notes)
                    cmds['C']=policy(frames,rate,True,notes,cues[at])
                    full={k:(c2.held(ends,v,len(i)),c2.held(ends,f,len(i)).astype(bool))
                          for k,(v,f) in cmds.items()}
                    full['D']=(np.where(voice,desired-src,0.),need)
                    row={k:metrics(rate,src,desired,voice,v,f,need,n,end,family==1,mode=='correct')
                         for k,(v,f) in full.items()}
                    rows[f'{family}/{variant}/{mode}']=dict(family=name,
                        sha256=hashlib.sha256(dry.tobytes()).hexdigest(),metrics=row,
                        command_hash={k:hashlib.sha256(full[k][0].tobytes()).hexdigest() for k in ['A','B','C']})
        result[rate]=rows
    return result


if __name__=='__main__':
    print(json.dumps(run(*sys.argv[1:]),indent=2,allow_nan=False))
