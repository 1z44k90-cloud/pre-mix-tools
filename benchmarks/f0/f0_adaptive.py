"""Held-out offline NACF window experiment. See F0_ADAPTIVE_PROTOCOL.md."""
from collections import deque
from dataclasses import dataclass
import json
import math
import platform
from statistics import median
import sys
from time import perf_counter_ns

import numpy as np

from f0_compare import HOP_SECONDS, RATES, autocorrelation, percentile

HOP_MS = HOP_SECONDS * 1000
MIN_DWELL_HOPS = 3
ENGAGE_CENTS = 12
RELEASE_CENTS = 6
ENGAGE_SCORE = 0.90
RECOVERY_SCORE = 0.80
MODES = ("fixed_32", "fixed_24", "adaptive")


def cents(hz, expected):
    return 1200 * math.log2(hz / expected)


@dataclass(frozen=True)
class Observation:
    hz: float | None
    periodicity: float | None


class Selector:
    def __init__(self):
        self.window_ms = 32
        self.previous = deque(maxlen=3)
        self.last_switch = 0

    def choose(self, hop_index):
        """Decide from earlier observations. The current frame is unavailable."""
        next_window, reason = self.window_ms, None
        latest = self.previous[-1] if self.previous else None
        weak = latest is not None and (
            latest.hz is None or latest.periodicity is None or latest.periodicity < RECOVERY_SCORE
        )
        if self.window_ms == 24 and weak:
            next_window, reason = 32, "recovery"
        elif hop_index - self.last_switch >= MIN_DWELL_HOPS and len(self.previous) == 3:
            if all(item.hz is not None for item in self.previous):
                first, middle, last = self.previous
                delta = cents(middle.hz, first.hz)
                recent = cents(last.hz, middle.hz)
                if self.window_ms == 32:
                    reliable = all(
                        item.periodicity is not None and item.periodicity >= ENGAGE_SCORE
                        for item in self.previous
                    )
                    same_direction = delta * recent > 0
                    if reliable and same_direction and min(abs(delta), abs(recent)) >= ENGAGE_CENTS:
                        next_window, reason = 24, "moving"
                elif max(abs(delta), abs(recent)) <= RELEASE_CENTS:
                    next_window, reason = 32, "steady"
        if reason is not None:
            self.window_ms = next_window
            self.last_switch = hop_index
        return self.window_ms, reason

    def observe(self, estimate):
        self.previous.append(estimate)


@dataclass(frozen=True)
class Scenario:
    name: str
    category: str
    start_hz: float = 0
    end_hz: float = 0
    onset: float = 0.0
    ramp_start: float = 0.0
    ramp_end: float = 0.0
    seed: int = 21617
    profile: int = 0


SCENARIOS = (
    Scenario("seeded_white", "noise"),
    Scenario("seeded_colored", "noise", seed=76213, profile=1),
    Scenario("attack_a", "attack", 203.7, onset=0.237, profile=0),
    Scenario("attack_i", "attack", 311.13, onset=0.173, seed=76213, profile=1),
    Scenario("bass_d2", "bass", 73.42),
    Scenario("bass_g2", "bass", 98.0, profile=1),
    Scenario("wide_vibrato", "vibrato", 196.0),
    Scenario("ramp_up_1", "ramp", 103.8, 280.0, ramp_start=0.207, ramp_end=0.712),
    Scenario("ramp_down_1", "ramp", 342.2, 126.4, ramp_start=0.191, ramp_end=0.731),
    Scenario("ramp_up_2", "ramp", 154.7, 399.1, ramp_start=0.216, ramp_end=0.657, profile=1),
    Scenario("ramp_down_2", "ramp", 260.3, 78.9, ramp_start=0.175, ramp_end=0.731, profile=1),
)
FORMANTS = (
    ((610, 100, 1.0), (1230, 130, 0.62), (2610, 180, 0.25)),
    ((340, 80, 1.0), (2100, 165, 0.75), (3180, 200, 0.24)),
)


def synthesize(scenario, rate):
    time = np.arange(rate) / rate
    rng = np.random.default_rng(scenario.seed)
    white = rng.standard_normal(rate)
    if scenario.category == "noise":
        if scenario.profile == 1:
            colored = np.empty(rate)
            memory = 0.0
            for n, sample in enumerate(white):
                memory = 0.88 * memory + 0.12 * sample
                colored[n] = memory
            return (0.23 * colored + 0.06 * white).tolist(), np.zeros(rate)
        return (0.15 * white).tolist(), np.zeros(rate)

    frequency = np.full(rate, scenario.start_hz)
    if scenario.category == "ramp":
        progress = np.clip((time - scenario.ramp_start) / (scenario.ramp_end - scenario.ramp_start), 0, 1)
        frequency *= np.power(scenario.end_hz / scenario.start_hz, progress)
    elif scenario.category == "vibrato":
        frequency *= np.power(2.0, 49 * np.sin(math.tau * 5.1 * time + 0.73) / 1200)
    phase = 0.47 + (math.tau / rate) * np.concatenate(([0.0], np.cumsum(frequency[:-1])))
    audio = np.zeros(rate)
    for h in range(1, 21):
        amplitude = np.full(rate, 0.03)
        for formant, width, gain in FORMANTS[scenario.profile]:
            amplitude += gain / (1 + np.square((h * frequency - formant) / width))
        audio += amplitude * np.sin(h * phase + 0.29 * h * h) / h ** 0.9
    background_scale = 0.018
    if scenario.category == "attack":
        relative = np.maximum(time - scenario.onset, 0.0)
        envelope = np.minimum(relative / 0.024, 1.0) ** 1.5
        audio *= envelope
        background_scale = 0.023
    truth = np.where(time < scenario.onset, 0.0, frequency)
    return (0.55 * audio + background_scale * white).tolist(), truth


@dataclass(frozen=True)
class Detection:
    end: int
    center: int
    observation: Observation
    duration_us: float
    window_ms: int
    switch_reason: str | None


def run_detector(audio, rate, mode, kernel=autocorrelation):
    hop_samples = round(rate * HOP_SECONDS)
    windows = {ms: round(rate * ms / 1000) for ms in (24, 32)}
    selector = Selector() if mode == "adaptive" else None
    fixed_window = 24 if mode == "fixed_24" else 32
    detections = []
    for hop_index, end in enumerate(range(windows[32], len(audio) + 1, hop_samples)):
        started = perf_counter_ns()
        window_ms, reason = selector.choose(hop_index) if selector else (fixed_window, None)
        width = windows[window_ms]
        estimate = Observation(*kernel(audio[end - width:end], rate))
        if selector:
            selector.observe(estimate)
        elapsed = (perf_counter_ns() - started) / 1000
        detections.append(Detection(end, end - width // 2, estimate, elapsed, window_ms, reason))
    return detections


def quantile(values, fraction=0.95):
    amount = percentile(values, fraction)
    return round(amount, 4) if amount is not None else None


def is_octave(error):
    return abs(error) >= 1150 and abs(error - 1200 * round(error / 1200)) <= 50


def acquisition(detections, rate, event_seconds, target):
    for first, second in zip(detections, detections[1:]):
        if first.end - 1 < event_seconds * rate:
            continue
        if all(item.observation.hz is not None
               and abs(cents(item.observation.hz, target)) <= 25
               for item in (first, second)):
            return round(1000 * (second.end / rate - event_seconds), 4)
    return None


def summarize(rate, scenario, mode, truth, detections):
    center_errors, end_errors, scores = [], [], []
    ramp_end_errors = {}
    stable_hz = None
    jitter = []
    voicing = dict(voiced=0, estimates=0, false_positives=0, unvoiced=0, octaves=0)
    switches = []
    last_switch = 0
    for index, detection in enumerate(detections):
        hz = detection.observation.hz
        expected_end = truth[detection.end - 1]
        expected_center = truth[detection.center]
        ramp_active = scenario.ramp_start <= (detection.end - 1) / rate < scenario.ramp_end
        if detection.switch_reason:
            switches.append({"hop": index, "window_ms": detection.window_ms,
                             "reason": detection.switch_reason, "dwell_ms": (index - last_switch) * HOP_MS})
            last_switch = index
        if detection.observation.periodicity is not None:
            scores.append(detection.observation.periodicity)
        if expected_end <= 0:
            voicing["unvoiced"] += 1
            voicing["false_positives"] += hz is not None
            continue
        voicing["voiced"] += 1
        if hz is None:
            stable_hz = None
            continue
        voicing["estimates"] += 1
        error_end = cents(hz, expected_end)
        end_errors.append(abs(error_end))
        if expected_center > 0:
            center_errors.append(abs(cents(hz, expected_center)))
        voicing["octaves"] += is_octave(error_end)
        if ramp_active:
            ramp_end_errors[detection.end] = abs(error_end)
        if scenario.category == "bass":
            if stable_hz is not None:
                jitter.append(abs(cents(hz, stable_hz)))
            stable_hz = hz
    metrics = {
        "scenario": scenario.name, "category": scenario.category, "sample_rate_hz": rate, "mode": mode,
        "frames": len(detections), **voicing,
        "coverage": voicing["estimates"] / voicing["voiced"] if voicing["voiced"] else None,
        "end_within_50_cents": sum(error <= 50 for error in end_errors),
        "center_evaluated_frames": len(center_errors),
        "center_p95_ct": quantile(center_errors), "end_p95_ct": quantile(end_errors),
        "ramp_active_end_p95_ct": quantile(list(ramp_end_errors.values())),
        "periodicity_p05": quantile(scores, 0.05),
        "periodicity_median": round(median(scores), 4) if scores else None,
        "bass_jitter_p95_ct_per_hop": quantile(jitter),
        "short_window_frames": sum(item.window_ms == 24 for item in detections),
        "switches": switches,
        "cpu_p95_us": quantile([item.duration_us for item in detections]),
    }
    if scenario.category == "ramp":
        metrics["acquisition_ms"] = acquisition(detections, rate, scenario.ramp_end, scenario.end_hz)
    elif scenario.category == "attack":
        metrics["acquisition_ms"] = acquisition(detections, rate, scenario.onset, scenario.start_hz)
    return metrics, ramp_end_errors


def experiment():
    rows, common_ramp = [], {mode: [] for mode in MODES}
    totals = {
        mode: dict(voiced=0, estimates=0, octaves=0, unvoiced=0,
                   false_positives=0, timing=[], ramp_errors=[])
        for mode in MODES
    }
    for rate in RATES:
        for scenario in SCENARIOS:
            audio, truth = synthesize(scenario, rate)
            elapsed_by_mode = {}
            current_ramp = {}
            for mode in MODES:
                detections = run_detector(audio, rate, mode)
                row, ramp = summarize(rate, scenario, mode, truth, detections)
                elapsed_by_mode[mode] = [item.duration_us for item in detections]
                current_ramp[mode] = ramp
                totals[mode]["ramp_errors"].extend(ramp.values())
                for key in ("voiced", "estimates", "octaves", "unvoiced", "false_positives"):
                    totals[mode][key] += row[key]
                totals[mode]["timing"].extend(elapsed_by_mode[mode])
                rows.append(row)
            shared = set.intersection(*(set(ramp) for ramp in current_ramp.values()))
            for mode in MODES:
                common_ramp[mode].extend(current_ramp[mode][key] for key in shared)
    aggregate = {}
    for mode, stats in totals.items():
        aggregate[mode] = {
            **{key: stats[key] for key in ("voiced", "estimates", "octaves", "unvoiced", "false_positives")},
            "coverage": stats["estimates"] / stats["voiced"],
            "ramp_active_end_p95_ct": percentile(stats["ramp_errors"], 0.95),
            "ramp_common_end_p95_ct": percentile(common_ramp[mode], 0.95),
            "ramp_error_count": len(stats["ramp_errors"]), "ramp_common_count": len(common_ramp[mode]),
            "cpu_p95_us": percentile(stats["timing"], 0.95),
        }
    reference, adaptive = aggregate["fixed_32"], aggregate["adaptive"]
    gain = 1 - adaptive["ramp_active_end_p95_ct"] / reference["ramp_active_end_p95_ct"]
    coverage_loss = reference["coverage"] - adaptive["coverage"]
    cpu_ratio = adaptive["cpu_p95_us"] / reference["cpu_p95_us"]
    gates = {
        "ramp_p95_reduction_at_least_15pct": gain >= 0.15,
        "coverage_loss_at_most_1pp": coverage_loss <= 0.01,
        "no_octave_error_increase": adaptive["octaves"] <= reference["octaves"],
        "no_unvoiced_false_positive_increase": adaptive["false_positives"] <= reference["false_positives"],
        "cpu_p95_at_most_1_25x": cpu_ratio <= 1.25,
    }
    return {
        "platform": platform.platform(), "python_version": sys.version.split()[0], "numpy_version": np.__version__,
        "rates_hz": RATES, "window_options_ms": [24, 32], "hop_ms": HOP_MS,
        "predeclared_protocol_sha256": "82fc5698df4c8426be900f299a788a2d51ff513b329446ce613b2c31305d8872",
        "aggregate": aggregate, "gates": gates, "accepted": all(gates.values()),
        "adaptive_deltas": {"ramp_p95_reduction": gain, "coverage_loss": coverage_loss, "cpu_p95_ratio": cpu_ratio},
        "rows": rows,
    }


if __name__ == "__main__":
    print(json.dumps(experiment(), indent=2, allow_nan=False))
