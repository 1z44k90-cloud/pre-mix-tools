"""Run with one BLAS thread. Usage: python calibrate.py results.json"""
import itertools
import json
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'p5'))
from retrospective import FS, pole_sets
from trial import correct, voice

STATES = np.array([[750., 2200.], [600., 1700.]])
BW = np.array([100., 150.])
N = FS
DELAY = 604
UP = 2**(300/1200)


def transfer(hz, formants):
    z = np.exp(-2j*np.pi*hz[:, None]/FS)
    radius = np.exp(-np.pi*BW/FS)
    return 1 / np.prod(1-2*radius*np.cos(2*np.pi*formants/FS)*z+radius**2*z**2, axis=1)


def synth(f0, scale=1.):
    hz = np.arange(1, int(4400/f0)+1)*f0
    t = np.arange(N)/FS
    y = np.zeros(N)
    for section, formants in enumerate(STATES):
        part = np.array_split(np.arange(N), 2)[section]
        y[part] = np.real(np.exp(2j*np.pi*t[part,None]*hz) @ transfer(hz, formants*scale))
    return y*.5/max(abs(y))


@lru_cache(maxsize=8)
def harmonic_projection(f0):
    hz = np.arange(1, int(4400/f0)+1)*f0
    n = np.arange(-voice.HALF,voice.HALF)/FS
    osc = np.exp(2j*np.pi*n[:,None]*hz)
    return hz, np.linalg.pinv(np.column_stack((osc.real,osc.imag)))


def fit(segment, f0):
    hz, project = harmonic_projection(f0)
    a,b = np.split(project@segment,2)
    # Exclude top partials that may leave the synthesized source band after shifting.
    keep = hz<3900
    logamp = np.log(np.maximum(1e-12,np.hypot(a,b)[keep]))
    def residual(f):
        e = np.log(abs(transfer(hz[keep],f))) - logamp
        return e-e.mean()
    opt = least_squares(residual,[700,2000],bounds=([350,1250],[1150,3300]))
    if not opt.success:
        raise RuntimeError(opt.message)
    return opt.x, float(np.sqrt(np.mean(opt.fun**2))*20/np.log(10))


def summarize(values, truth):
    v=np.asarray(values)
    valid=np.isfinite(v).all(axis=1)
    absolute=100*abs(v[valid]/truth-1)
    return dict(n=int(valid.sum()), total=len(v),
                median_hz=np.median(v[valid],axis=0).tolist() if valid.any() else None,
                p95_error_pct=np.percentile(absolute,95,axis=0).tolist() if valid.any() else None)


def measure(f0):
    x=synth(f0)
    padded=np.pad(x,(DELAY,0))
    recovered=padded[DELAY:]
    identity=x.copy()
    assert np.array_equal(identity,x) and np.array_equal(recovered,x)
    span=np.full(N,4*FS/f0)
    def reader(ct):
        return correct.render_delays(x,np.full(N,2**(ct/1200)),span)
    cases={'dry':(x,f0,1.),'identity':(identity,f0,1.),'delay':(padded[:N],f0,1.),
           'compensated':(recovered,f0,1.),'reader_unity':(reader(0),f0,1.),
           'positive':(synth(f0,UP),f0,UP)}
    for ct in (-100,100):
        shifted=f0*2**(ct/1200)
        cases[f'ideal_{ct}']=(synth(shifted),shifted,1.)
        cases[f'reader_{ct}']=(reader(ct),shifted,1.)
    results={}
    for name,(y,f,scale) in cases.items():
        if name in ('identity','compensated'):
            results[name]=results['dry']
            continue
        sections=[]
        for i,target in enumerate(STATES*scale):
            centers=np.rint((i*.5+np.arange(.1,.401,.02))*FS).astype(int)
            ordinal=[]; nearest=[]; fitted=[]; misfit=[]
            for c,p in zip(centers,pole_sets(y,centers)):
                pairs=list(itertools.combinations(p,2))
                ordinal.append(p[:2] if len(p)>=2 else [np.nan]*2)
                nearest.append(min(pairs,key=lambda v:sum((v/target-1)**2)) if pairs else [np.nan]*2)
                val,err=fit(y[c-voice.HALF:c+voice.HALF],f)
                fitted.append(val); misfit.append(err)
            sections.append(dict(ordinal=summarize(ordinal,target),privileged=summarize(nearest,target),
                                 fit=summarize(fitted,target),median_fit_residual_db=float(np.median(misfit))))
        results[name]=sections
    edges=np.arange(N//2-882,N//2+883,147)
    boundary={}
    for name in ('dry','delay','compensated'):
        boundary[name]=[float(p[1]) if len(p)>=2 else None for p in pole_sets(cases[name][0],edges)]
    screens={}
    for method in ('ordinal','fit'):
        failures=[]
        for i in range(2):
            for case in ('dry','ideal_-100','ideal_100','positive'):
                m=results[case][i][method]
                if m['n']<max(10,.9*m['total']) or max(m['p95_error_pct'])>10:
                    failures.append([case,i+1,'coverage_or_accuracy'])
            dry=results['dry'][i][method]['median_hz']
            pos=results['positive'][i][method]['median_hz']
            if dry is None or pos is None or min(np.array(pos)/dry)<1.1000000001:
                failures.append(['positive',i+1,'change'])
        screens[method]=dict(passed=not failures,failures=failures)
    return dict(cases=results,boundary_centers=edges.tolist(),boundary_f2_hz=boundary,
                identity_exact=True,delay_compensated_exact=True,screens=screens)


if __name__=='__main__':
    Path(sys.argv[1]).write_text(json.dumps({f:measure(f) for f in (125,220)},indent=2,allow_nan=False)+'\n')
