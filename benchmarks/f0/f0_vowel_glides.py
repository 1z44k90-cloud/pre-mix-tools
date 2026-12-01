"""Deterministic synthetic vowel and portamento comparison for PITCH."""
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
import json
import math
import platform
from statistics import median
import sys
import time

import numpy as np

from f0_compare import ALGORITHMS, HOP_SECONDS, RATES, WINDOW_SECONDS, percentile

FORMANTS = {
    "a": ((730, 90, 1.0), (1090, 100, 0.6), (2440, 150, 0.25)),
    "i": ((270, 60, 1.0), (2290, 140, 0.6), (3010, 160, 0.25)),
    "u": ((300, 55, 1.0), (870, 90, 0.6), (2240, 140, 0.25)),
}
REGISTERS_HZ = (82.41, 146.83, 246.94, 369.99)
GLIDE_START = 0.20
GLIDE_END = 0.80
HARMONICS = 24

Kernel = Callable[[Sequence[float], int], tuple[float | None, float | None]]


@dataclass(frozen=True)
class Frame:
    samples: tuple[float, ...]
    sample_rate: int
    end_sample_exclusive: int

    @property
    def center_sample(self) -> int:
        return self.end_sample_exclusive - len(self.samples) // 2

    @property
    def available_at_ms(self) -> float:
        return 1000 * self.end_sample_exclusive / self.sample_rate


@dataclass(frozen=True)
class Detection:
    hz: float | None
    confidence_score: float | None
    confidence_kind: str | None
    center_sample: int
    end_sample_exclusive: int
    available_at_ms: float
    compute_us: float


@dataclass(frozen=True)
class Detector:
    name: str
    kernel: Kernel
    confidence_kind: str | None

    def estimate(self, frame: Frame) -> Detection:
        started = time.perf_counter_ns()
        hz, score = self.kernel(frame.samples, frame.sample_rate)
        elapsed = (time.perf_counter_ns() - started) / 1000
        return Detection(hz, score, self.confidence_kind, frame.center_sample,
                         frame.end_sample_exclusive, frame.available_at_ms, elapsed)


DETECTORS = (
    Detector("zero_crossing", ALGORITHMS["zero_crossing"], None),
    Detector("normalized_autocorrelation", ALGORITHMS["normalized_autocorrelation"],
             "normalized_periodicity_peak_not_calibrated"),
)


@dataclass(frozen=True)
class Scenario:
    kind: str
    vowel: str
    start_hz: float
    end_hz: float

    @property
    def is_glide(self) -> bool:
        return self.start_hz != self.end_hz


SCENARIOS = tuple(
    Scenario("sustained", vowel, hz, hz)
    for vowel in FORMANTS
    for hz in REGISTERS_HZ
) + (
    Scenario("glide_up", "a", 110.0, 330.0),
    Scenario("glide_down", "a", 330.0, 110.0),
)


def synthesize(scenario: Scenario, rate: int) -> tuple[np.ndarray, np.ndarray]:
    """A harmonic excitation with a deterministic, formant-shaped spectrum."""
    seconds = np.arange(rate) / rate
    fraction = np.clip((seconds - GLIDE_START) / (GLIDE_END - GLIDE_START), 0.0, 1.0)
    truth = scenario.start_hz * np.power(scenario.end_hz / scenario.start_hz, fraction)
    base_phase = 0.37 + (math.tau / rate) * np.concatenate(([0.0], np.cumsum(truth[:-1])))
    audio = np.zeros(rate)
    for harmonic in range(1, HARMONICS + 1):
        harmonic_hz = harmonic * truth
        envelope = np.full(rate, 0.015)
        for center, bandwidth, gain in FORMANTS[scenario.vowel]:
            envelope += gain / (1 + np.square((harmonic_hz - center) / bandwidth))
        # A fixed phase per harmonic makes the corpus reproducible without an RNG.
        audio += (envelope / harmonic ** 0.8) * np.sin(
            harmonic * base_phase + 0.43 * harmonic * harmonic
        )
    return 0.75 * audio / np.max(np.abs(audio)), truth


def frames(audio: Sequence[float], sample_rate: int) -> Iterator[Frame]:
    window = round(sample_rate * WINDOW_SECONDS)
    hop = round(sample_rate * HOP_SECONDS)
    for end in range(window, len(audio) + 1, hop):
        yield Frame(tuple(audio[end-window:end]), sample_rate, end)


def cents(hz: float, expected: float) -> float:
    return 1200 * math.log2(hz / expected)


def p95_rounded(values: list[float]) -> float | None:
    value = percentile(values, 0.95)
    return round(value, 4) if value is not None else None


def summarize(detector: Detector, scenario: Scenario, rate: int, truth: np.ndarray,
              inputs: tuple[Frame, ...]) -> dict:
    results = [detector.estimate(frame) for frame in inputs]
    emitted = [result for result in results if result.hz is not None]
    errors = [abs(cents(result.hz, truth[result.center_sample])) for result in emitted]
    octave = sum(
        error >= 1150 and abs(error - 1200 * round(error / 1200)) <= 50
        for error in errors
    )
    confidence = [result.confidence_score for result in emitted
                  if result.confidence_score is not None]
    row = {
        "detector": detector.name,
        "scenario": scenario.kind,
        "vowel": scenario.vowel,
        "f0_start_hz": scenario.start_hz,
        "f0_end_hz": scenario.end_hz,
        "sample_rate_hz": rate,
        "frames": len(results),
        "estimates": len(emitted),
        "within_50_cents": sum(error <= 50 for error in errors),
        "octave_errors": octave,
        "center_p95_absolute_cents": p95_rounded(errors),
        "center_max_absolute_cents": round(max(errors), 4) if errors else None,
        "confidence_kind": detector.confidence_kind,
        "confidence_median_on_emission": round(median(confidence), 4) if confidence else None,
        "runtime_p95_us": p95_rounded([result.compute_us for result in results]),
    }
    if scenario.is_glide:
        glide_start_sample = round(GLIDE_START * rate)
        glide_end_sample = round(GLIDE_END * rate)
        active = [
            result for result in results
            if result.center_sample >= glide_start_sample
            and result.end_sample_exclusive - 1 < glide_end_sample
        ]
        active_voiced = [result for result in active if result.hz is not None]
        end_errors = [
            cents(result.hz, truth[result.end_sample_exclusive - 1]) for result in active_voiced
        ]
        centered_errors = [
            cents(result.hz, truth[result.center_sample]) for result in active_voiced
        ]
        slope_cents_per_ms = cents(scenario.end_hz, scenario.start_hz) / (1000 * (GLIDE_END - GLIDE_START))
        lag = [
            -end_error / slope_cents_per_ms
            for end_error, center_error in zip(end_errors, centered_errors)
            if abs(center_error) <= 50
        ]
        acquisition = next((
            result.available_at_ms - 1000 * GLIDE_END
            for first, result in zip(results, results[1:])
            if first.end_sample_exclusive - 1 >= glide_end_sample
            and first.hz is not None and result.hz is not None
            and abs(cents(first.hz, scenario.end_hz)) <= 10
            and abs(cents(result.hz, scenario.end_hz)) <= 10
        ), None)
        row.update({
            "active_glide_frames": len(active),
            "active_glide_estimates": len(active_voiced),
            "active_glide_center_p95_absolute_cents": p95_rounded(list(map(abs, centered_errors))),
            "active_glide_end_p95_absolute_cents": p95_rounded(list(map(abs, end_errors))),
            "active_glide_lag_eligible_frames": len(lag),
            "active_glide_median_lag_ms": round(median(lag), 3) if lag else None,
            "end_acquisition_2_consecutive_frames_ms": round(acquisition, 3) if acquisition is not None else None,
        })
    return row


def main():
    rows = []
    for rate in RATES:
        for scenario in SCENARIOS:
            audio, truth = synthesize(scenario, rate)
            inputs = tuple(frames(audio.tolist(), rate))
            for detector in DETECTORS:
                rows.append(summarize(detector, scenario, rate, truth, inputs))
    print(json.dumps({
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "platform": platform.platform(),
        "samples_per_second": RATES,
        "window_ms": 1000 * WINDOW_SECONDS,
        "hop_ms": 1000 * HOP_SECONDS,
        "harmonics": HARMONICS,
        "glide_start_ms": 1000 * GLIDE_START,
        "glide_end_ms": 1000 * GLIDE_END,
        "rows": rows,
    }, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
