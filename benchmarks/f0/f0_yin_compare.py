"""Compare YIN and unchanged NACF on identical PRE-MIX TOOLS PR11/PR12 frames."""
from collections import Counter
import json
import math
import platform
from statistics import median
import sys

import numpy as np

from f0_compare import (
    EXTRAS, HOP_SECONDS, MAX_HZ, MIN_HZ, MIN_RMS, ORIGINAL, RATES, WINDOW_SECONDS,
    autocorrelation, fixture,
)
from f0_vowel_glides import Detector, SCENARIOS, cents, frames, p95_rounded, summarize, synthesize
from f0_yin import CMNDF_THRESHOLD, detect, yin

DETECTORS = (
    Detector("normalized_autocorrelation", autocorrelation, "normalized_periodicity_peak_not_calibrated"),
    Detector("yin", yin, "one_minus_cmndf_not_calibrated"),
)


def summarize_pr11(detector, signal, rate, truth, inputs):
    errors, runtimes = [], []
    estimates = false_positives = voiced = unvoiced = 0
    step_acquisition = None
    for frame in inputs:
        result = detector.estimate(frame)
        runtimes.append(result.compute_us)
        expected = truth[result.center_sample]
        if expected is None:
            unvoiced += 1
            false_positives += result.hz is not None
            continue
        voiced += 1
        if result.hz is None:
            continue
        estimates += 1
        errors.append(abs(cents(result.hz, expected)))
        if signal == "step" and step_acquisition is None and result.end_sample_exclusive >= rate // 2:
            if abs(cents(result.hz, 330)) <= 10:
                step_acquisition = 1000 * (result.end_sample_exclusive - rate // 2) / rate
    return {
        "corpus": "PR11",
        "detector": detector.name,
        "scenario": signal,
        "sample_rate_hz": rate,
        "frames": len(inputs),
        "voiced_frames": voiced,
        "unvoiced_frames": unvoiced,
        "voiced_estimates": estimates,
        "within_50_cents": sum(error <= 50 for error in errors),
        "octave_errors": sum(error >= 1150 and abs(error - 1200 * round(error / 1200)) <= 50
                             for error in errors),
        "unvoiced_false_positives": false_positives,
        "center_p95_absolute_cents": p95_rounded(errors),
        "center_max_absolute_cents": round(max(errors), 4) if errors else None,
        "runtime_median_us": round(median(runtimes), 4),
        "runtime_p95_us": p95_rounded(runtimes),
        "step_acquisition_ms": step_acquisition,
    }


def paired_rows():
    for rate in RATES:
        for signal in (*ORIGINAL, *EXTRAS):
            audio, truth = fixture(signal, rate)
            inputs = tuple(frames(audio, rate))
            for detector in DETECTORS:
                row = summarize_pr11(detector, signal, rate, truth, inputs)
                if detector.name == "yin":
                    row["yin_status_counts"] = dict(Counter(
                        detect(frame.samples, rate).status for frame in inputs
                    ))
                yield row
        for scenario in SCENARIOS:
            audio, truth = synthesize(scenario, rate)
            inputs = tuple(frames(audio.tolist(), rate))
            for detector in DETECTORS:
                row = summarize(detector, scenario, rate, truth, inputs)
                if detector.name == "yin":
                    row["yin_status_counts"] = dict(Counter(
                        detect(frame.samples, rate).status for frame in inputs
                    ))
                yield {"corpus": "PR12", **row}


def main():
    print(json.dumps({
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "platform": platform.platform(),
        "window_ms": WINDOW_SECONDS * 1000,
        "hop_ms": HOP_SECONDS * 1000,
        "sample_rates_hz": RATES,
        "pitch_range_hz": [MIN_HZ, MAX_HZ],
        "min_rms": MIN_RMS,
        "yin_cmndf_threshold": CMNDF_THRESHOLD,
        "yin_fixed_integration_width": "frame_samples - ceil(sample_rate / min_hz) - 1",
        "rows": list(paired_rows()),
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
