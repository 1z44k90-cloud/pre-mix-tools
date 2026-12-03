"""Post-hoc triage only. Each window is selected on the dry annotation, before reading wet F0."""
import json
import sys
import numpy as np

f=np.load(sys.argv[1]);t=f['time']; ref=f['reference_hz']; annotated=np.maximum(ref,1)
cents=1200*np.log2(annotated/440)
out={}
for label,width in [('glide_like',15),('vibrato_like',36)]:
    candidates=[]
    for i in range(len(t)-width):
        sl=slice(i,i+width)
        if np.any(ref[sl]<=0): continue
        contour=cents[sl]
        sm=np.convolve(contour,np.ones(3)/3,'valid')
        delta=np.diff(sm); span=np.ptp(sm)
        signs=np.sign(delta[abs(delta)>1])
        reversals=int(sum(np.diff(signs)!=0))
        if label=='glide_like':
            if reversals>1 or not 40<span<350:continue
            score=abs(sm[-1]-sm[0])/(sum(abs(delta))+1e-9)*min(span,200)
        else:
            if not (3<=reversals<=6 and 18<span<130 and abs(sm[-1]-sm[0])<span*.5):continue
            score=-abs(span-60)-abs(reversals-4)
        candidates.append((score,i))
    out[label]=None
    if candidates:
        _,i=max(candidates);sl=slice(i,i+width)
        row={'start_s':float(t[i]),'end_s':float(t[i+width-1]),'relative':{}}
        for method in ['half','full','plus100']:
            dry=f['dry'][sl];wet=f[method][sl]
            ok=np.isfinite(dry)&np.isfinite(wet)
            if sum(ok)<3:continue
            movement=1200*np.log2(wet[ok]/dry[ok])
            row['relative'][method]=dict(n=int(sum(ok)),wet_dry_rms_ct=float(np.sqrt(np.mean(movement**2))),
                excursion_fraction=float(np.ptp(np.log2(wet[ok]))/np.ptp(np.log2(dry[ok]))))
        out[label]=row
print(json.dumps(out,indent=2,allow_nan=False))
