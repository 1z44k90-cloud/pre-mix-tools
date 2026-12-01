"""Run with python3 f0_lab.py. Deterministic monophonic F0 benchmark, no dependencies."""
import json
import math
from statistics import median


def fixture(kind, rate):
    """Return audio and interval frequency for each sample in a one-second phrase."""
    audio, truth = [], []
    phase = 0.37
    for n in range(rate):
        hz = 220.0
        if kind == "step" and n >= rate // 2:
            hz = 330.0
        elif kind == "vibrato":
            hz *= 2 ** (35 * math.sin(math.tau * 6 * n / rate) / 1200)
        elif kind not in ("steady", "step"):
            raise ValueError(kind)
        audio.append(0.8 * math.sin(phase))
        truth.append(hz)
        phase = (phase + math.tau * hz / rate) % math.tau
    return audio, truth


def estimate(frame, rate):
    """Median period between interpolated rising zero crossings. Offline baseline."""
    crossings = [i - 1 - a / (b - a) for i, (a, b) in
                 enumerate(zip(frame, frame[1:]), 1) if a <= 0 < b]
    if len(crossings) < 3:
        return None
    period = median(b - a for a, b in zip(crossings, crossings[1:]))
    return rate / period


def measure(kind, rate):
    audio, truth = fixture(kind, rate)
    window, hop = round(rate * 0.032), round(rate * 0.01)
    errors = []
    total = 0
    delay = None
    for end in range(window, len(audio) + 1, hop):
        total += 1
        hz = estimate(audio[end-window:end], rate)
        if hz is None:
            continue
        # Timestamp error at frame center. Acquisition uses causal frame end.
        errors.append(abs(1200 * math.log2(hz / truth[end-window//2])))
        if kind == "step" and end >= rate//2 and delay is None:
            if abs(1200 * math.log2(hz / 330)) <= 10:
                delay = 1000 * (end - rate//2) / rate
    errors.sort()
    return dict(signal=kind, rate=rate, frames=total, voiced=len(errors),
                max_ct=round(max(errors), 4) if errors else None,
                p95_ct=round(errors[math.ceil(0.95*len(errors))-1], 4) if errors else None,
                step_acquisition_ms=delay)


if __name__ == "__main__":
    for rate in (44100, 48000):
        for kind in ("steady", "step", "vibrato"):
            print(json.dumps(measure(kind, rate)))
