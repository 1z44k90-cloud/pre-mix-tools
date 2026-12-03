"""Offline P4. Run: python bypass.py FRAMES EXTRACTED_VOCADITO OUTPUT"""
import hashlib
import io
import json
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy import ndimage
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'p3'))
import voice
import correct

FS = voice.FS
D = round(.040 * FS)
RAMP = round(.010 * FS)
HASHES = {31: 'c3e68dddd4d6a6d34d135042f76ed74cf4b85208c2483a2d4a331d717af99356',
          25: 'cf155e4fd681331d34f316e421803255c449acb0393fa55cd23079ed103b37af'}


def aligned(x, ratio, span):
    """Output indexed by source time; sample n is emitted at n+D, tail zero-filled."""
    assert np.ceil(span.max()/2) <= D
    n = np.arange(len(x))
    phase = np.r_[0., np.cumsum((1-ratio[:-1])/span[:-1])] % 1
    wet = np.zeros_like(x)
    for offset in (0, .5):
        p = (phase + offset) % 1
        wet += np.sin(np.pi*p)**2 * np.interp(n-span*(p-.5), n, x, left=0, right=0)
    return wet


def ramp(gate):
    weight = np.empty(len(gate))
    level = 0
    for i, on in enumerate(gate):
        level = min(RAMP, level+1) if on else max(0, level-1)
        weight[i] = level/RAMP
    return weight


def measure(exe, src, out, clip):
    wav = src / f'vocadito_{clip}.wav'
    assert hashlib.sha256(wav.read_bytes()).hexdigest() == HASHES[clip]
    fs, pcm = wavfile.read(wav)
    assert fs == FS and pcm.ndim == 1 and pcm.dtype == np.int16
    x = pcm.astype(float)/32768
    ann = np.loadtxt(src / f'vocadito_{clip}_f0.csv', delimiter=',')
    centers = np.arange(voice.HALF+4, len(x)-voice.HALF-4, voice.HOP)
    ref = ann[np.argmin(abs(centers[:, None]/FS-ann[:, 0]), axis=1), 1]
    midi = 69+12*np.log2(np.maximum(1, ref)/440)
    dev = 100*(np.floor(midi+.5)-midi)
    uv = ~ndimage.maximum_filter1d((ref>0).astype(int), 11).astype(bool)
    quiet = np.zeros(len(x), bool)
    for c in centers[uv]:
        quiet[c-220:c+220] = True
    dry_f, dry_p = voice.features(x, centers)[:2]
    stable = ((ndimage.maximum_filter1d(midi, 5)-ndimage.minimum_filter1d(midi, 5)<=.15)
              & np.isfinite(dry_f) & (ndimage.minimum_filter1d(ref, 5)>0))
    eligible = stable & (abs(dev)>=15) & (abs(dev)<=45)
    result = {}
    rows = {}
    waves = {'dry': x}
    original = correct.render_delays
    for amount in (.5, 1.):
        captured = {}
        def capture(audio, ratio, span):
            captured.update(ratio=ratio, span=span)
            return original(audio, ratio, span)
        with patch.object(correct, 'render_delays', capture):
            baseline, _ = correct.process(x, FS, exe, set(range(12)), amount)
        ratio, span = captured['ratio'], captured['span']
        gate = ratio != 1
        wet = aligned(x, ratio, span)
        w = ramp(gate)
        hard = np.where(gate, wet, x)
        fade = x+w*(wet-x)
        for name, y in [('original', baseline), ('aligned', hard), ('fade', fade)]:
            f, poles = voice.features(y, centers)[:2]
            rows[name, amount] = 1200*np.log2(f/dry_f)
            if amount != 1:
                continue
            waves[name] = y
            err = (y-x)**2
            switches = np.flatnonzero(np.diff(gate))+1
            distance = ndimage.distance_transform_edt(~np.isin(np.arange(len(x)), switches))
            total = err[quiet].sum()
            form = stable & np.isfinite(f) & np.isfinite(poles).all(1) & np.isfinite(dry_p).all(1)
            result[name] = dict(quiet_samples=int(quiet.sum()),
                residual_dbfs=float(voice.db(np.sqrt(np.mean(err[quiet])))),
                quiet_wet_samples=int((quiet & gate).sum()),
                residual_energy_outside_20ms_pct=100*err[quiet & (distance>.020*FS)].sum()/total,
                residual_energy_gate_off_pct=100*err[quiet & ~gate].sum()/total,
                peak_first_difference_fs=float(max(abs(np.diff(y)))),
                f2_p95_pct=float(np.percentile(abs(poles[form,1]/dry_p[form,1]-1)*100,95)),
                f2_frames=int(form.sum()))
        if amount == 1:
            transition = (w>0) & (w<1)
            labels, count = ndimage.label(transition)
            deficits = []
            for s in ndimage.find_objects(labels):
                expected = np.sum(((1-w)*x*x+w*wet*wet)[s])
                if expected > 1e-12:
                    deficits.append(10*np.log10(np.sum(fade[s]**2)/expected))
            oracle = np.where(quiet, x, baseline)
            result['controls'] = dict(fade_intervals=count, fade_energy_p5_db=float(np.percentile(deficits,5)),
                aligned_hard_switch_term_max_fs=max(abs(np.diff(gate.astype(float))*(wet-x)[1:])),
                fade_switch_term_max_fs=max(abs(np.diff(w)*(wet-x)[1:])),
                unity_aligned_peak_error=max(abs(aligned(x,np.ones_like(x),span)-x)),
                oracle_quiet_peak_error=max(abs(oracle[quiet]-x[quiet])),
                measured_quiet_gate_on_duration_ms=1000*np.sum(quiet & gate)/FS)
    for name in ('original','aligned','fade'):
        common = eligible & np.isfinite(rows[name,.5]) & np.isfinite(rows[name,1.])
        result[name]['intensity_frames'] = int(common.sum())
        result[name]['intensity_error_med_ct_half_full'] = [
            float(np.median(abs(rows[name,a][common]-a*dev[common]))) for a in (.5,1.)]
        result[name]['signed_motion_med_ct_half_full'] = [
            float(np.median(rows[name,a][common]*np.sign(dev[common]))) for a in (.5,1.)]
    # Choose the highest baseline quiet residual event on the held-out take for listening only.
    if clip == 25:
        c = np.argmax(np.where(quiet,(waves['original']-x)**2,0))
        start = max(0,min(len(x)-2*FS,c-FS))
        result['excerpt_source_start_sample'] = int(start)
        for name in ('dry','original','fade'):
            samples = waves[name][start:start+2*FS]
            assert np.max(abs(samples)) < 1
            wavfile.write(out/f'V25-{name}.wav',FS,np.rint(32768*samples).astype('<i2'))
    return result


if __name__ == '__main__':
    exe, src, out = sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3])
    out.mkdir(parents=True, exist_ok=True)
    results = {clip: measure(exe,src,out,clip) for clip in (31,25)}
    (out/'results.json').write_text(json.dumps(results,indent=2,allow_nan=False)+'\n')
