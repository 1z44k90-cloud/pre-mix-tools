"""Offline comparison against the original PRE-MIX TOOLS zero-crossing baseline."""
import json
import math
import platform
import random
import sys
import time
import tracemalloc
from statistics import median

import numpy as np

from f0_lab import estimate as zero_crossing
from f0_lab import fixture as original_fixture

RATES = (44100, 48000)
ORIGINAL = ("steady", "step", "vibrato")
EXTRAS = ("weak_fundamental", "missing_fundamental", "silence", "white_noise")
WINDOW_SECONDS = 0.032
HOP_SECONDS = 0.010
MIN_HZ = 60.0
MAX_HZ = 800.0
MIN_RMS = 1e-5
PERIODICITY_THRESHOLD = 0.75
NEAR_BEST_PEAK_RATIO = 0.90


def fixture(signal, rate):
    if signal in ORIGINAL:
        return original_fixture(signal, rate)
    if signal == "silence":
        return [0.0] * rate, [None] * rate
    if signal == "white_noise":
        rng = random.Random(1729)
        return [rng.uniform(-0.5, 0.5) for _ in range(rate)], [None] * rate
    if signal in ("weak_fundamental", "missing_fundamental"):
        frequency = 220.0
        fundamental = 0.025 if signal == "weak_fundamental" else 0.0
        audio = []
        for n in range(rate):
            phase = math.tau * frequency * n / rate + 0.37
            audio.append(fundamental * math.sin(phase)
                         + 0.6 * math.sin(2 * phase)
                         + 0.21 * math.sin(3 * phase + 0.8))
        return audio, [frequency] * rate
    raise ValueError(signal)


def autocorrelation(frame, rate):
    """Return F0 and the normalized peak used as a periodicity score."""
    samples = np.asarray(frame, dtype=np.float64)
    size = len(samples)
    if size < 4 or not np.all(np.isfinite(samples)):
        return None, None
    samples = samples - samples.mean()
    minimum_lag = max(2, math.floor(rate / MAX_HZ))
    maximum_lag = min(size - 2, math.ceil(rate / MIN_HZ))
    if maximum_lag <= minimum_lag:
        return None, None

    cumulative_energy = np.cumsum(np.square(samples))
    total_energy = cumulative_energy[-1]
    if total_energy < size * MIN_RMS ** 2:
        return None, None

    # Padding prevents wrapped products from contributing to these lags.
    fft_size = 1 << (2 * size - 2).bit_length()
    spectrum = np.fft.rfft(samples, n=fft_size)
    raw = np.fft.irfft(np.square(np.abs(spectrum)), n=fft_size)
    lags = np.arange(minimum_lag - 1, maximum_lag + 2)
    denominators = np.sqrt(
        cumulative_energy[size - lags - 1]
        * np.maximum(0.0, total_energy - cumulative_energy[lags - 1])
    )
    scores = np.divide(raw[lags], denominators,
                       out=np.zeros_like(denominators), where=denominators > 0)
    peaks = np.flatnonzero((scores[1:-1] > scores[:-2])
                           & (scores[1:-1] >= scores[2:])
                           & (scores[1:-1] >= PERIODICITY_THRESHOLD)) + 1
    if not len(peaks):
        return None, None

    cutoff = max(PERIODICITY_THRESHOLD, NEAR_BEST_PEAK_RATIO * max(scores[peaks]))
    index = int(peaks[scores[peaks] >= cutoff][0])
    left, center, right = scores[index - 1:index + 2]
    curvature = left - 2 * center + right
    adjustment = 0.5 * (left - right) / curvature if curvature < 0.0 else 0.0
    hz = rate / (lags[index] + adjustment)
    if not MIN_HZ <= hz <= MAX_HZ:
        return None, None
    return float(hz), float(center)


def original_baseline(frame, rate):
    return zero_crossing(frame, rate), None


ALGORITHMS = {
    "zero_crossing": original_baseline,
    "normalized_autocorrelation": autocorrelation,
}


def absolute_error(hz, expected):
    return abs(1200 * math.log2(hz / expected))


def percentile(values, fraction):
    if not values:
        return None
    ordered = sorted(values)
    return ordered[math.ceil(fraction * len(ordered)) - 1]


def measure(algorithm, signal, rate):
    audio, truth = fixture(signal, rate)
    window = round(rate * WINDOW_SECONDS)
    hop = round(rate * HOP_SECONDS)
    voiced_frames = correctly_covered = unvoiced_frames = false_positives = 0
    errors, timings = [], []
    octave_errors = 0
    step_delay = None
    for end in range(window, len(audio) + 1, hop):
        frame = audio[end - window:end]
        start_ns = time.perf_counter_ns()
        hz, _ = algorithm(frame, rate)
        timings.append((time.perf_counter_ns() - start_ns) / 1_000)
        expected = truth[end - window // 2]
        if expected is None:
            unvoiced_frames += 1
            false_positives += hz is not None
            continue
        voiced_frames += 1
        if hz is None:
            continue
        error = absolute_error(hz, expected)
        errors.append(error)
        correctly_covered += error <= 50
        octave_count = round(error / 1200)
        octave_errors += octave_count >= 1 and abs(error - 1200 * octave_count) <= 50
        if signal == "step" and step_delay is None and end >= rate // 2:
            if absolute_error(hz, 330.0) <= 10:
                step_delay = 1000 * (end - rate // 2) / rate
    return {
        "signal": signal,
        "sample_rate_hz": rate,
        "frame_count": voiced_frames + unvoiced_frames,
        "voiced_frames": voiced_frames,
        "voiced_estimates": len(errors),
        "voiced_coverage": len(errors) / voiced_frames if voiced_frames else None,
        "voiced_within_50_cents": correctly_covered,
        "unvoiced_frames": unvoiced_frames,
        "unvoiced_false_positives": false_positives,
        "octave_errors": octave_errors,
        "median_absolute_cents": round(median(errors), 4) if errors else None,
        "p95_absolute_cents": round(percentile(errors, 0.95), 4) if errors else None,
        "max_absolute_cents": round(max(errors), 4) if errors else None,
        "step_acquisition_ms": step_delay,
        "runtime_median_us": round(median(timings), 3),
        "runtime_p95_us": round(percentile(timings, 0.95), 3),
    }


def traced_allocation_peak(algorithm, rate):
    audio, _ = fixture("weak_fundamental", rate)
    frame = audio[:round(rate * WINDOW_SECONDS)]
    algorithm(frame, rate)  # Exclude first-use initialization.
    tracemalloc.start()
    try:
        algorithm(frame, rate)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()


def main():
    rows = []
    for name, algorithm in ALGORITHMS.items():
        for rate in RATES:
            for signal in (*ORIGINAL, *EXTRAS):
                rows.append({"algorithm": name, **measure(algorithm, signal, rate)})
    print(json.dumps({
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "platform": platform.platform(),
        "window_ms": WINDOW_SECONDS * 1000,
        "hop_ms": HOP_SECONDS * 1000,
        "autocorrelation_search_hz": [MIN_HZ, MAX_HZ],
        "autocorrelation_min_rms": MIN_RMS,
        "autocorrelation_min_peak": PERIODICITY_THRESHOLD,
        "autocorrelation_first_peak_relative_threshold": NEAR_BEST_PEAK_RATIO,
        "rows": rows,
        "warm_frame_tracemalloc_peak_bytes": {
            name: {rate: traced_allocation_peak(fn, rate) for rate in RATES}
            for name, fn in ALGORITHMS.items()
        },
    }, indent=2))


if __name__ == "__main__":
    main()
