"""Run from a checkout. Arguments: P2 frame adapter, stream_test binary, stream_impulse binary."""
import io
import json
import platform
from pathlib import Path
import subprocess
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"p2"))
from correct import process


def run(x, rate, block, amount, mask, mode):
    args = [sys.argv[2], str(rate), str(block), str(amount), str(sum(1 << n for n in mask)), mode]
    result = subprocess.run(args, input=x.astype(np.float64).tobytes(), capture_output=True, check=True)
    size, allocations, p99, maximum = map(float, result.stderr.split())
    return np.frombuffer(result.stdout, np.float64), dict(object_bytes=int(size), observed_new=int(allocations),
                                                          p99_us=p99, max_us=maximum)


def test(rate):
    chromatic = range(12)
    t = np.arange(2*rate)/rate
    freq = 220 * 2**(32/1200)
    x = .34*np.sin(2*np.pi*freq*t) + .12*np.sin(4*np.pi*freq*t+.26)
    x *= np.clip((t-.15)*100,0,1)*np.clip((1.85-t)*100,0,1)
    differences, cost = {}, {}
    for name, amount, mask in [('dry',0.,chromatic),('half',.5,chromatic),('full',1.,chromatic),
                               ('scale',1.,[0,2,4,5,7,9,11])]:
        source = x if name != 'scale' else .5*np.sin(2*np.pi*220*2**(112/1200)*t)
        oracle,_ = process(source,rate,sys.argv[1],mask,amount)
        for block in (64,128,256,0):
            y, stats = run(source,rate,block,amount,mask,'steady')
            error = float(np.max(np.abs(y-oracle)))
            assert error <= 1e-6 and np.all(np.isfinite(y)), (name,block,error)
            if name == 'dry':
                assert y.tobytes() == source.tobytes()
            differences[f'{name}/{block}'] = error
            if name == 'full': cost[str(block)] = stats
    half = len(x)//2
    repeated = np.tile(x[:half],2)
    y,_ = run(repeated,rate,0,1.,chromatic,'reset')
    assert np.array_equal(y[:half],y[half:])
    y,_ = run(x,rate,0,1.,chromatic,'events')
    points = [len(x)//4,half,3*len(x)//4]
    assert np.array_equal(y[points[0]:half],x[points[0]:half])
    assert np.all(np.isfinite(y))
    for b in (64,128,256):
        z,_ = run(x,rate,b,1.,chromatic,'events')
        assert np.array_equal(z,y)
    raw_jumps = [float(abs(y[p]-y[p-1])) for p in points]
    dry_jumps = [float(abs(x[p]-x[p-1])) for p in points]
    return dict(max_abs_parity=differences, fixed_state_bytes=cost['64']['object_bytes'],
                block_timing=cost, reset_identity=True, bypass_interval_identity=True,
                events=['bypass_enter','bypass_leave','parameter_change'],
                event_jump_fs=raw_jumps,dry_jump_fs=dry_jumps,
                max_next_hop_difference_after_parameter_jump_fs=float(max(abs(np.diff(y[points[2]:points[2]+rate//100+2])))))


if __name__ == '__main__':
    impulses=np.loadtxt(io.BytesIO(subprocess.check_output([sys.argv[3]])),ndmin=2)
    print(json.dumps(dict(platform=platform.platform(), configurations={r:test(r) for r in (44100,48000)},
                          impulse_columns=['rate','ct','impulse_index','first','peak','last'],
                          impulse_samples=impulses.astype(int).tolist()),indent=2))
