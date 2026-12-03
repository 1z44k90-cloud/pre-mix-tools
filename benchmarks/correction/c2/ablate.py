"""From repo root: python3 benchmarks/correction/c2/ablate.py /path/to/frames"""
import io
import json
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'c1'))
import compare as c1


def rms(y):
    return float(np.sqrt(np.mean(y*y)))


def extract(audio, rate):
    raw = subprocess.run([sys.argv[1], str(rate)], input=audio.tobytes(),
                         stdout=subprocess.PIPE, check=True).stdout
    return np.loadtxt(io.BytesIO(raw))


def held(ends, values, n):
    return np.repeat(np.r_[0., values], np.diff(np.r_[0, ends, n]))


def score(t, source, command, target):
    rate = round(1 / t[1])
    def mask(a, b):
        return (t >= a) & (t < b)
    wet = source + command
    vibrato = mask(1.6, 2.3)
    last = abs(wet[mask(3.4, 4.4)] - target) > 2
    ix = np.flatnonzero(last)
    return dict(hold_mae=float(np.mean(abs(wet[mask(.6, 1.3)]))),
                vibrato_fraction=float(np.ptp(wet[vibrato])/np.ptp(source[vibrato])),
                glide_rms=rms(command[mask(2.6, 3.3)]),
                settled_ms=None if last[-1] else float(1000*(ix[-1]+1)/rate if ix.size else 0))


def ablation(rate):
    t, source, voice = c1.stimulus(rate)
    truth = 440 * 2**(source/1200)
    dry, _ = c1.render(truth, voice, rate)
    observed = extract(dry, rate)
    ends = observed[:, 0].astype(int)
    now = ends-1
    mid = np.maximum(now-round(.016*rate), 0)
    tracks = {'current': truth[now]*voice[now], 'midpoint': truth[mid]*voice[mid],
              'nacf': observed[:, 1]}
    gf = (t[now] >= 2.6) & (t[now] < 3.3)
    gs = (t >= 2.6) & (t < 3.3)
    chromatic = 100*np.floor(source/100+.5)
    per_sample = chromatic - source
    rows, pairwise = {}, {}
    for name, freq in tracks.items():
        assert np.all(freq[gf] > 0)
        row = dict(input_error_rms_ct=rms(1200*np.log2(freq[gf]/truth[now][gf])))
        for method in ['instant', 'center80']:
            v = np.asarray(c1.commands(np.column_stack([ends, freq]), rate, method))[:,1]
            cmd = held(ends, v, len(t))
            target = np.where(freq > 0, np.floor((1200*np.log2(np.maximum(freq,1)/440)+v)/100+.5), 0)
            # For smoothed controller derive the selected note from its own center,
            # since adding its command to the raw measurement need not yield that note.
            if method == 'center80':
                center = None
                prev = 0
                for i,(end,hz) in enumerate(zip(ends,freq)):
                    if hz:
                        val = 1200*np.log2(hz/440)
                        center = val if center is None else center - np.expm1(-(end-prev)/rate/.080)*(val-center)
                        target[i] = np.floor(center/100+.5)
                    else:
                        center=None
                    prev=end
            row[method] = dict(**score(t,source,cmd,200),
                max_step_ct=float(np.max(abs(np.diff(v)))),
                target_switches_glide=int(np.count_nonzero(np.diff(target[gf]))),
                staircase_error_rms=rms((source+cmd-chromatic)[gs]))
            pairwise[name,method] = cmd[gs]
        rows[name] = row
    contrasts = {}
    for method in ['instant','center80']:
        for a,b in [('current','midpoint'),('midpoint','nacf'),('current','nacf')]:
            contrasts[f'{a}_vs_{b}_{method}'] = rms(pairwise[a,method]-pairwise[b,method])
    contrasts['ideal_sample_vs_held_instant'] = rms(per_sample[gs]-pairwise['current','instant'])
    contrasts['ideal_sample_glide_rms'] = rms(per_sample[gs])
    contrasts['ideal_current_instant_vs_center80'] = rms(pairwise['current','instant']-pairwise['current','center80'])
    contrasts['unity_glide_rms'] = rms(np.zeros_like(per_sample[gs]))
    return dict(tracks=rows,command_contrasts_ct=contrasts)


def protect(freq):
    flags = []
    active = False
    previous = None
    direction = count = misses = 0
    for hz in freq:
        current = 1200*np.log2(hz/440) if hz>0 else None
        if current is None or previous is None:
            active = False
            direction = count = misses = 0
        else:
            delta = current - previous
            sign = int(np.sign(delta)) if .6 <= abs(delta) <= 7 else 0
            if active:
                misses = 0 if sign == direction else misses+1
                if misses >= 2:
                    active = False
                    count = direction = misses = 0
            if not active:
                count = count+1 if sign and sign == direction else int(bool(sign))
                direction = sign
                active = count >= 5
        flags.append(active)
        previous = current
    return np.array(flags)


def reserved(rate):
    t = np.arange(round(5.4*rate))/rate
    source = np.select([t<1.4,t<2.4,t<3.4],
        [-22., -10+28*np.sin(11*np.pi*(t-1.4)), 180-210*(t-2.4)],175.)
    dry,_ = c1.render(440*2**(source/1200),(t>=.4)&(t<4.4),rate)
    noise=(t>=4.4)&(t<4.9)
    dry[noise]=np.random.default_rng(7241).normal(0,.06,int(sum(noise)))
    frames=extract(dry,rate)
    ends=frames[:,0].astype(int)
    pos=ends/rate
    regions={'hold':(.6,1.3),'vibrato':(1.6,2.3),'glide':(2.6,3.3),
             'after_step':(3.6,4.3),'noise':(4.6,4.8),'silence':(5.1,5.3)}
    result={}
    for method in ['instant','center80','protected80']:
        base='center80' if method=='protected80' else method
        v=np.array(c1.commands(frames,rate,base))[:,1]
        flags=protect(frames[:,1]) if method=='protected80' else np.zeros(len(v),bool)
        v[flags]=0.
        cmd=held(ends,v,len(t))
        m=score(t,source,cmd,200)
        openings=flags & ~np.r_[False,flags[:-1]]
        fractions, starts = {}, {}
        for name,(a,b) in regions.items():
            region=(pos>=a)&(pos<b)
            fractions[name]=float(np.mean(flags[region]))
            starts[name]=int(sum(openings[region]))
        quiet=((pos>=4.6)&(pos<4.8))|((pos>=5.1)&(pos<5.3))
        gates=dict(hold=m['hold_mae']<=2,vibrato=.8<=m['vibrato_fraction']<=1.2,
                   glide=m['glide_rms']<=25,release=m['settled_ms'] is not None and m['settled_ms']<120,
                   finite=bool(np.isfinite(cmd).all()),unvoiced=bool((v[frames[:,1]==0]==0).all()),
                   quiet=bool((v[quiet]==0).all()),
                   no_false_open=all(n==0 for region,n in starts.items() if region!='glide'))
        result[method]=dict(metrics=m,protected_fraction=fractions,openings=starts,
                            gates=gates,pass_all=all(gates.values()))
    return result


if __name__ == '__main__':
    rates=(44100,48000)
    diagnostic={r:ablation(r) for r in rates}
    activated=all(x['tracks']['current']['instant']['glide_rms']>25 for x in diagnostic.values())
    print(json.dumps(dict(ablation=diagnostic, trigger=activated,
                     reserved={r:reserved(r) for r in rates} if activated else {}),indent=2,allow_nan=False))
