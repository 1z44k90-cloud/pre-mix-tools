"""Offline C1. Run python3 compare.py /path/to/frames; requires NumPy."""
import io
import json
import math
import subprocess
import sys

import numpy as np


def stimulus(rate):
    t = np.arange(round(4.9 * rate)) / rate
    cents = np.select([t < 1.4, t < 2.4, t < 3.4],
                      [24., 12 + 30 * np.sin(10 * np.pi * (t - 1.4)), 200 * (t - 2.4)], 180.)
    voiced = (t >= .4) & (t < 4.4)
    return t, cents, voiced


def render(hz, voiced, rate):
    # Integrate phase continuously including changes of control frame.
    step = hz / rate
    cycles = np.r_[0., np.cumsum(step[:-1])]
    wave = np.zeros(len(hz))
    for h in range(1, 14):
        freq = hz * h
        envelope = .04 + np.exp(-.5 * ((freq - 800) / 180)**2)
        envelope += .75 * np.exp(-.5 * ((freq - 2300) / 250)**2)
        wave += envelope * np.sin(2 * np.pi * h * cycles) / np.sqrt(h)
    return .15 * wave * voiced, cycles


def commands(frames, rate, method):
    last_end, center = 0, None
    changes = []
    for end, hz in frames:
        end = int(end)
        command = 0.
        if hz > 0:
            value = 1200 * math.log2(hz / 440.)
            if method == 'instant' or center is None:
                center = value
            else:
                alpha = -math.expm1(-(end - last_end) / (rate * .080))
                center += alpha * (value - center)
            target = 100 * math.floor(center / 100 + .5)
            command = np.clip(target - center, -50., 50.)
        else:
            center = None
        changes.append((end, command))
        last_end = end
    return changes


def spectral_peaks(x, rate):
    # Resolve strongest harmonic in each of the two formant bands on a stable vowel.
    window = x[round(.8 * rate):round(1.2 * rate)]
    spectrum = abs(np.fft.rfft(window * np.hanning(len(window))))
    axis = np.fft.rfftfreq(len(window), 1 / rate)
    result = []
    for low, high in [(550., 1100.), (1900., 2700.)]:
        indexes = np.flatnonzero((axis >= low) & (axis <= high))
        result.append(float(axis[indexes[np.argmax(spectrum[indexes])]]))
    return result


def run(rate, executable):
    t, source, voiced = stimulus(rate)
    hz = 440 * 2**(source / 1200)
    dry, _ = render(hz, voiced, rate)
    raw = subprocess.run([executable, str(rate)], input=dry.tobytes(), stdout=subprocess.PIPE,
                         check=True).stdout
    frames = np.loadtxt(io.BytesIO(raw))
    dry_peaks = spectral_peaks(dry, rate)
    result = {}
    for method in ['instant', 'center80']:
        changes = commands(frames, rate, method)
        command = np.zeros(len(t))
        for i, (start, value) in enumerate(changes):
            stop = changes[i+1][0] if i+1 < len(changes) else len(t)
            command[start:stop] = value
        wet_hz = hz * 2**(command / 1200)
        wet, cycles = render(wet_hz, voiced, rate)
        realized = source + command
        vib = (t >= 1.6) & (t < 2.3)
        glide = (t >= 2.6) & (t < 3.3)
        settled = abs(realized[round(3.4*rate):round(4.4*rate)]-200) <= 2.
        outside = np.flatnonzero(~settled)
        settle = int(outside[-1])+1 if len(outside) else 0
        cents_error = np.mean(abs(realized[(t >= .6) & (t < 1.3)]))
        excursion = np.ptp(realized[vib])/np.ptp(source[vib])
        glide_error = np.sqrt(np.mean(command[glide]**2))
        values = np.asarray([v for _, v in changes])
        neutral = bool(np.all(values[frames[:,1] == 0] == 0))
        finite = bool(np.isfinite(wet).all() and np.isfinite(values).all())
        result[method] = dict(hold_mae_ct=cents_error, vibrato_fraction=excursion,
            glide_rms_ct=glide_error, unvoiced_unity=neutral, finite=finite,
            first_voiced_ms=(frames[frames[:,1]>0,0][0]/rate-.4)*1000,
            settled_ms=1000*settle/rate if settle<len(settled) else None,
            max_command_step_ct=np.max(abs(np.diff(np.r_[0., values]))),
            max_phase_increment_error_rad=2*np.pi*np.max(abs(np.diff(cycles)-wet_hz[:-1]/rate)),
            spectral_peak_shift_hz=np.subtract(spectral_peaks(wet,rate),dry_peaks).tolist(),
            pass_all=bool(cents_error<=2 and .8<=excursion<=1.2 and glide_error<=25 and neutral and finite))
    return result


if __name__ == '__main__':
    print(json.dumps({r: run(r, sys.argv[1]) for r in (44100, 48000)}, indent=2, allow_nan=False))
