"""python clicks.py SOURCE_WAV P6_LOGIC_ZIP OUTPUT_JSON"""
import hashlib
import inspect
import io
import json
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile

from compare import FS, correct, heads, psola
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'f0'))
from f0_compare import autocorrelation


def commands(x, amount=1., mask=None):
    nwin=round(.032*FS)
    records=[]
    for end in range(nwin,len(x)+1,FS//100):
        f,c=autocorrelation(x[end-nwin:end],FS)
        records.append('%d %.15g %.15g\n'%(end,f or 0,c or 0))
    params={}
    render=correct.render_delays
    def capture(x,ratio,span):
        params.update(ratio=ratio,span=span)
        return render(x,ratio,span)
    with patch.object(correct.subprocess,'run',return_value=SimpleNamespace(stdout=''.join(records).encode())),patch.object(correct,'render_delays',capture):
        a,_=correct.process(x,FS,'oracle',set(range(12)) if mask is None else mask,amount)
    return a,params['ratio'],params['span']


def grain_trace(x,ratio,span,g):
    # Observe the frozen function after it accumulates each run, before normalization.
    lines,first=inspect.getsourcelines(psola)
    line=first+next(i for i,s in enumerate(lines) if 'valid=den>' in s)
    den=np.zeros(len(x)); held=np.r_[x[1:],x[-1]]
    source_marks=[];dest_marks=[];skips=[]
    def trace(frame,event,arg):
        if frame.f_code is not psola.__code__: return None
        if event=='line' and frame.f_lineno==line:
            v=frame.f_locals
            start,end=v['start'],v['end']
            norm=v['den']; den[start:end]=norm
            y=np.zeros(len(norm)); src=v['source']; dest=v['dest']
            source_marks.extend(v['peaks']);dest_marks.extend(dest)
            for j,(d,s) in enumerate(zip(dest,src)):
                if j and np.searchsorted(v['peaks'],s)-np.searchsorted(v['peaks'],src[j-1])!=1:
                    skips.append(d)
                left=min(d-dest[j-1] if j else d-start,s-start)
                right=min(dest[j+1]-d if j+1<len(dest) else end-d,end-s)
                w=np.r_[np.linspace(0,1,left+1)[1:],np.linspace(1,0,right+1)[1:]]
                pos=np.minimum(len(x)-1,np.arange(s-left,s+right)+1)
                y[d-left-start:d+right-start]+=w*x[pos]
            valid=norm>1e-12
            held[start:end][valid]=y[valid]/norm[valid]
        return trace
    old=sys.gettrace()
    try:
        sys.settrace(trace)
        y,_,_=psola(x,ratio,span,g)
    finally:
        sys.settrace(old)
    return y,np.r_[x[0],held[:-1]],den,source_marks,dest_marks,skips


def biggest(v,limit=8):
    work=abs(v).copy();res=[]
    for _ in range(limit):
        i=int(work.argmax());res.append(i)
        work[max(0,i-220):i+221]=0
    return res


def main(src,kit):
    assert hashlib.sha256(kit.read_bytes()).hexdigest()=='9ffedbc771d891b252379f118effe429bf7abaf939b5eaa5fe6de6e0c4146e0e'
    assert hashlib.sha256(src.read_bytes()).hexdigest()=='b509768315efad8120183b48e01d6090f1649d5bcc691241940dc7a100274ab8'
    fs,pcm=wavfile.read(src);x=pcm[:6*FS].astype(float)/32768
    a,r,span=commands(x);g=r!=1
    n=np.arange(len(x))
    delays,w=heads(r,span)
    def read(d,weights):
        return sum(weight*np.interp(n-delay,n,x,left=0.) for delay,weight in zip(d,weights))
    # Re-advance the previous source locations by one sample with all other state held.
    prev=lambda z:np.concatenate((z[...,:1],z[...,:-1]),axis=-1)
    reader=read(delays,w)
    hold_a=np.where(prev(g),read(prev(delays),prev(w)),x)
    # Advance phase as usual, but freeze span at the previous sample.
    phase=np.r_[0.,np.cumsum((1-r[:-1])/span[:-1])]%1
    phases=np.array([phase,(phase+.5)%1])
    oldspan=read(2+prev(span)*phases,w)
    geometry=np.where(prev(g),reader-oldspan,0.)
    switch=np.where(g,reader,x)-np.where(prev(g),reader,x)
    ps,hold_p,den,marks,dest,skips=grain_trace(x,r,span,g)
    out={}
    with zipfile.ZipFile(kit) as archive:
        key=json.loads(archive.read('CLAVE.json'))
        for name,meta in key.items():
            method=meta['method']
            _,pcm=wavfile.read(io.BytesIO(archive.read(name)))
            y={'dry':x,'A':a,'PSOLA':ps}[method]
            delta=abs(pcm.astype(int)-np.rint(y*meta['gain']*32767).astype(int))
            assert delta.max()<=1,(method,delta.max())
            row=dict(max_pcm_error_lsb=int(delta.max()),nonidentical_samples=int(np.count_nonzero(delta)))
            out[method]=row
            if method=='dry':continue
            recorded=pcm.astype(float)/(32767*meta['gain'])
            held=hold_a if method=='A' else hold_p
            internal=y-held
            second=np.r_[0,0,np.diff(recorded,2)]
            def event(i):
                return dict(sample=i,time_s=i/FS,recorded_step_fs=recorded[i]-recorded[i-1],
                    frozen_geometry_step_fs=held[i]-y[i-1],internal_fs=internal[i],
                    dry_step_fs=x[i]-x[i-1],second_difference_fs=second[i],
                    gate_edge=bool(g[i]!=g[i-1]),ratio_delta_ct=1200*np.log2(r[i]/r[i-1]),
                    span_delta_samples=span[i]-span[i-1],
                    **(dict(gate_term_fs=switch[i],span_term_fs=geometry[i],
                           phase_term_fs=internal[i]-switch[i]-geometry[i]) if method=='A' else
                       dict(den_before=den[i-1],den_after=den[i],nearest_source_mark_samples=int(min(abs(np.asarray(marks)-i))),
                            nearest_synthesis_mark_samples=int(min(abs(np.asarray(dest)-i))),
                            nearest_repeat_skip_samples=int(min(abs(np.asarray(skips)-i))) if skips else None)))
            row['largest_internal']=[event(i) for i in biggest(internal)]
            row['largest_recorded_curvature']=[event(i) for i in biggest(second)]
            row['max_internal_fs']=float(max(abs(internal)))
            if method=='PSOLA':
                supported=den>1e-12
                row.update(den_min_positive=float(min(den[supported])),den_max=float(max(den)),
                    samples_partial_weight=int(np.sum(supported & (abs(den-1)>1e-10))),
                    synthesis_marks=len(dest),repeat_skip_count=len(skips))
    return out


if __name__=='__main__':
    Path(sys.argv[3]).write_text(json.dumps(main(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,allow_nan=False)+'\n')
