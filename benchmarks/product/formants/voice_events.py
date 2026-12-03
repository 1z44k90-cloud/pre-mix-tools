"""python voice_events.py FRAMES CORPUS_DIR RETROSPECTIVE_JSON OUTPUT_JSON"""
import io
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy import ndimage
from scipy.io import wavfile

from heldout import FS, correct, estimate, pole_sets, voice

H = voice.HALF


def describe(padded, center):
    seg = padded[center-H:center+H]
    fit = estimate(seg)[1]
    poles, = pole_sets(padded,[center])
    bins = abs(np.fft.rfft(seg*np.hanning(len(seg))))
    envelope = ndimage.gaussian_filter1d(np.log(np.maximum(1e-6,bins)),10)[5:251]*20/np.log(10)
    def optional(x):
        return float(x) if np.isfinite(x) else None
    return dict(fit=optional(fit),ordinal=float(poles[1]) if len(poles)>=2 else None,
                f0=optional(voice.yin(seg))), envelope-envelope.mean()


def heads(ratio, span):
    phase=np.r_[0.,np.cumsum((1-ratio[:-1])/span[:-1])]%1
    p=np.array([phase,(phase+.5)%1])
    return 2+span*p,np.sin(np.pi*p)**2


def freeze(x, indices, delays, weights, gate):
    wet=sum(w*np.interp(indices-d,np.arange(len(x)),x,left=0.) for d,w in zip(delays,weights))
    return np.where(gate[indices],wet,x[indices])


def compare(values,control):
    return {k:float(1200*np.log2(v/control[k])) if v and control[k] else None
            for k,v in values.items()}


def experiment(exe,src,arch):
    fs,pcm=wavfile.read(src/'Audio/vocadito_1.wav')
    assert fs==FS and pcm.ndim==1 and pcm.dtype==np.int16
    x=pcm.astype(float)/32768
    frames=np.loadtxt(io.BytesIO(subprocess.check_output([exe,str(fs)],input=x.tobytes())))
    good=np.r_[False,(frames[:,1]>0)&(frames[:,2]>=.85)]
    gate=np.repeat(good & np.r_[False,good[:-1]],np.diff(np.r_[0,frames[:,0].astype(int),len(x)]))
    captured={}
    render=correct.render_delays
    def capture(audio,ratio,span):
        captured.update(ratio=ratio,span=span)
        return render(audio,ratio,span)
    with patch.object(correct,'render_delays',capture):
        correct.process(x,fs,exe,set(range(12)),1.)
    nominal=captured['ratio']
    span=captured['span']
    gate &= nominal!=1
    events=arch['F2']['events']
    rows=[dict(time_s=e['t_s'],conditions={}) for e in events]
    for label,ratio in [('natural',nominal),('minus',np.where(gate,2**(-1/12),1.)),
                        ('plus',np.where(gate,2**(1/12),1.))]:
        y=np.where(gate,render(x,ratio,span),x)
        delays,weights=heads(ratio,span)
        for event,row in zip(events,rows):
            c=round(row['time_s']*fs)
            lo=4*((c-H-100)//4)
            idx=np.arange(lo,c+H+100)
            local=c-lo
            original=x[idx]
            aligned=freeze(x,idx,delays[:,c],weights[:,c],gate)
            assert abs(aligned[local]-y[c])<1e-9
            dry,ed=describe(original,local)
            ref,er=describe(aligned,local)
            wet,ew=describe(y[idx],local)
            if label=='natural':
                copy,ec=describe(original.copy(),local)
                assert dry==copy and np.array_equal(ed,ec)
                assert abs(wet['ordinal']-event['wet_hz'])<1e-4
                row['dry_hz']=dry
            sl=slice(c-H,c+H)
            row['active_fraction']=float(gate[sl].mean())
            row['conditions'][label]=dict(reference_hz=ref,wet_hz=wet,
                delays_samples=delays[:,c].tolist(),weights=weights[:,c].tolist(),
                mean_command_ct=float(np.mean(np.where(gate[sl],1200*np.log2(ratio[sl]),0))),
                aligned_ct=compare(wet,ref),raw_ct=compare(wet,dry),
                envelope_rms_db=float(np.sqrt(np.mean((ew-er)**2))))
    # Fixed-delay reader with no transposition has identical aligned PCM.
    fixed=np.full(len(x),4*fs/220)
    ones=np.ones_like(x)
    static=render(x,ones,fixed)
    delays,weights=heads(ones,fixed)
    i=np.arange(1000,8000)
    assert np.allclose(freeze(x,i,delays[:,2000],weights[:,2000],np.ones(len(x),bool)),
                       static[i],rtol=0,atol=1e-12)
    return rows


if __name__=='__main__':
    exe,src,arch,out=sys.argv[1:]
    rows=experiment(exe,Path(src),json.loads(Path(arch).read_text()))
    summary={}
    for k in ('fit','ordinal','f0'):
        stats={}
        for lab in ('natural','minus','plus'):
            allvals=[r['conditions'][lab]['aligned_ct'][k] for r in rows]
            a=np.array([v for v in allvals if v is not None])
            stats[lab]=dict(n=len(a),median_ct=float(np.median(a)),
                abs_change_p95_pct=float(np.percentile(100*abs(2**(a/1200)-1),95)))
        slopes=[]
        for r in rows:
            m,p=[r['conditions'][lab] for lab in ('minus','plus')]
            if r['active_fraction']>=.8 and None not in (p['aligned_ct'][k],m['aligned_ct'][k]):
                slopes.append((p['aligned_ct'][k]-m['aligned_ct'][k])/(p['mean_command_ct']-m['mean_command_ct']))
        stats['contrast']=dict(n=len(slopes),median_slope=float(np.median(slopes)) if slopes else None,
                               positive_fraction=float(np.mean(np.array(slopes)>0)) if slopes else None)
        summary[k]=stats
    Path(out).write_text(json.dumps(dict(events=rows,summary=summary),allow_nan=False,indent=2)+'\n')
