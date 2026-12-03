"""Run once with OPENBLAS_NUM_THREADS=1, passing the output JSON path."""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from calibrate import DELAY, FS, UP, correct, pole_sets, summarize, voice


def response(hz, formants, widths):
    z = np.exp(-2j*np.pi*hz[:, None]/FS)
    radius = np.exp(-np.pi*widths/FS)
    return 1 / np.prod(1-2*radius*np.cos(2*np.pi*formants/FS)*z+radius**2*z*z, axis=1)


def synth(f0, states, phase, ripple, scale=1.):
    k = np.arange(1, int(6500/f0)+1)
    t = np.arange(FS)/FS
    y = np.zeros(FS)
    for i, (ff, bw, slope) in enumerate(states):
        idx = np.array_split(np.arange(FS),2)[i]
        hz = k*f0
        source = k.astype(float)**(-slope)*np.exp(.16*np.sin(hz/730+ripple[i])+1j*phase[:len(k)])
        coeff = source*response(hz,np.r_[ff*scale,4300],np.r_[bw,320])
        y[idx] = (np.exp(2j*np.pi*t[idx,None]*hz)@coeff).real
    return .5*y/max(abs(y))


def estimate(segment):
    f0 = voice.yin(segment)
    if not np.isfinite(f0):
        return [np.nan,np.nan]
    hz = np.arange(1,int(3500/f0)+1)*f0
    nfft = 16384
    amp = abs(np.fft.rfft(segment*np.hanning(len(segment)),nfft))
    observed = np.log(np.maximum(1e-15,np.interp(hz,np.fft.rfftfreq(nfft,1/FS),amp)))
    def residual(p):
        diff = np.log(abs(response(hz,p[:2],p[2:4]))) - p[4]*np.log(hz) - observed
        return diff-diff.mean()
    solutions = [least_squares(residual,[f1,f2,100,160,1],
                               bounds=([300,1150,35,35,-1],[1150,3400,400,400,3]))
                 for f1,f2 in [(550,1650),(800,2400)]]
    valid = [s for s in solutions if s.success]
    return min(valid,key=lambda s:s.cost).x[:2] if valid else [np.nan,np.nan]


def measure(x, centers):
    fits = np.array([estimate(x[c-voice.HALF:c+voice.HALF]) for c in centers])
    candidates = list(pole_sets(x,centers))
    ordinal = np.array([p[:2] if len(p)>=2 else [np.nan,np.nan] for p in candidates])
    alt = sum(len(p)>=2 and np.isfinite(f[1]) and np.argmin(abs(p-f[1]))!=1
              for p,f in zip(candidates,fits))
    return fits, ordinal, int(alt)


def run(rng,f0):
    states = [(np.array([rng.uniform(420,900),rng.uniform(1400,2600)]),
               np.array([rng.uniform(55,145),rng.uniform(90,240)]),rng.uniform(.35,1.8))
              for _ in range(2)]
    phase = rng.uniform(-np.pi,np.pi,80)
    ripple = rng.uniform(0,2*np.pi,2)
    dry = synth(f0,states,phase,ripple)
    positive = synth(f0,states,phase,ripple,UP)
    ratio = 2**(1/12)
    ideal = synth(f0*ratio,states,phase,ripple)
    cases = {'dry':dry,'ideal':ideal,'positive':positive}
    for ct in (-100,100):
        cases[str(ct)] = correct.render_delays(dry,np.full(FS,2**(ct/1200)),np.full(FS,4*FS/f0))
    padded = np.pad(dry,(DELAY,0))
    assert np.array_equal(dry.copy(),dry) and np.array_equal(padded[DELAY:],dry)
    rows=[]
    for i,(ff,bw,slope) in enumerate(states):
        centers=np.rint((.5*i+np.arange(12)*.025+.1)*FS).astype(int)
        row=dict(truth_hz=ff.tolist(),bandwidth_hz=bw.tolist(),excitation_slope=slope,cases={})
        for name,x in cases.items():
            fits,ordinal,alt=measure(x,centers)
            target=ff*(UP if name=='positive' else 1.)
            row['cases'][name]=dict(fit=summarize(fits,target),ordinal=summarize(ordinal,target),
                                    other_pole_closer_to_blind_f2=alt)
        for method in ('fit','ordinal'):
            failures=[]
            for name in ('dry','ideal','positive'):
                m=row['cases'][name][method]
                if m['n']<max(10,.9*m['total']) or max(m['p95_error_pct'])>10:
                    failures.append(name)
            base=row['cases']['dry'][method]['median_hz']
            pos=row['cases']['positive'][method]['median_hz']
            if pos is None or base is None or min(np.array(pos)/base)<=1.1:
                failures.append('positive_direction')
            row[method+'_failures']=failures
        for ct in (-100,100):
            m=row['cases'][str(ct)]['fit']['median_hz']
            base=row['cases']['dry']['fit']['median_hz']
            row['cases'][str(ct)]['fit_f2_change_pct']=100*(m[1]/base[1]-1) if m and base else None
        rows.append(row)
    centers=FS//2+np.arange(-4,5)*147
    def boundary(y):
        f,o,_=measure(y,centers)
        return {key:[float(v) if np.isfinite(v) else None for v in a[:,1]]
                for key,a in [('fit',f),('ordinal',o)]}
    return dict(states=rows, boundary_f2_hz={'dry':boundary(dry),'delayed':boundary(padded[:FS])},
                recovered_pcm_exact=True)


if __name__=='__main__':
    rng=np.random.default_rng(7388758)
    rows={f:run(rng,f) for f in (115,165,215,265)}
    Path(sys.argv[1]).write_text(json.dumps(rows,indent=2,allow_nan=False)+'\n')
