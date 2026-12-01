"""H1 offline feasibility. Run with OPENBLAS_NUM_THREADS=1 python h1_trial.py."""
import json
import math
import platform
import sys
import tracemalloc
from time import perf_counter_ns

import numpy as np

from f0_adaptive import is_octave
from f0_compare import RATES, autocorrelation
from h1_detector import features, fit, predict

# Every recording (including both rates of a hypothetical source) belongs to
# only one split. Here each recording is generated at exactly one rate.
SPLITS = {"train": (0, 24), "validation": (1, 12), "test": (2, 24)}
METHODS = ("nacf24", "nacf32", "h1")
KINDS = ("steady", "rising", "vibrato", "falling")


def fixture(split, index):
    group, _ = SPLITS[split]
    seed = 41000 + 1000 * group + index
    rng = np.random.default_rng(seed)
    rate = RATES[(index // 4 + index % 4) % 2]
    kind = KINDS[index % 4]
    t = np.arange(round(rate * 0.55)) / rate
    # Interleaved disjoint integer pitch grids retain overlapping registers.
    base = 76 + 3 * ((13 * index) % 69) + group
    offset = np.clip((t - 0.22) / 0.12, 0, 1)
    depth = 300 + 3 * ((17 * index) % 130) + group
    modulation = np.zeros_like(t)
    if kind in ("rising", "falling"):
        modulation = (1 if kind == "rising" else -1) * depth * offset
        if kind == "falling":
            base *= 2
    elif kind == "vibrato":
        modulation = (t >= 0.22) * (33 + group) * np.sin(2 * np.pi * 5.5 * (t - 0.22))
    f0 = base * np.exp2(modulation / 1200)
    voiced = (t >= 0.09) & (t < 0.46)
    phase = 2 * np.pi * np.cumsum(f0) / rate
    weights = [0.04 if index % 3 == 0 else 0.65, 0.6, 0.32, 0.15]
    signal = sum(a * np.sin(h * phase + rng.uniform(-np.pi, np.pi))
                 for h, a in enumerate(weights, 1))
    attack = np.clip((t - 0.09) / 0.012, 0, 1)
    noise = rng.normal(0, rng.uniform(0.025, 0.13), len(t))
    noise[t < 0.045] = 0
    return seed, kind, rate, voiced * signal * attack + noise, np.where(voiced, f0, 0)


def frames(split):
    clips = []
    for index in range(SPLITS[split][1]):
        seed, kind, rate, audio, truth = fixture(split, index)
        width = round(rate * 0.032)
        rows = []
        for end in range(width, len(audio) + 1, round(rate * 0.01)):
            frame = audio[end - width:end]
            vector, controls = features(frame, rate)
            rows.append((frame, vector, controls, truth[end - 1], end))
        clips.append((seed, kind, rate, rows))
    return clips


def timed(call, *args):
    start = perf_counter_ns()
    result = call(*args)
    return result, (perf_counter_ns() - start) / 1000


def infer(frame, rate, model):
    vector, (_, hz32) = features(frame, rate)
    return predict(vector, hz32, model)


def score(clips, model, profile=False):
    output = []
    costs = {method: [] for method in METHODS}
    peaks = {method: [] for method in METHODS}
    for seed, kind, rate, rows in clips:
        scores = {}
        for method in METHODS:
            hit = tonal = emitted = octave = false = unvoiced = consecutive = 0
            acquired = None
            errors = []
            for frame, vector, controls, truth, end in rows:
                if method == "h1":
                    call, args = infer, (frame, rate, model)
                    hz = predict(vector, controls[1], model)
                else:
                    index = METHODS.index(method)
                    hz = controls[index]
                    width = round(rate * (0.024, 0.032)[index])
                    call, args = autocorrelation, (frame[-width:], rate)
                if profile:
                    observed, elapsed = timed(call, *args)
                    costs[method].append(elapsed)
                    if method != "h1":
                        observed = observed[0]
                    if observed != hz:
                        raise AssertionError("independent control or H1 replay differs")
                if truth <= 0:
                    false += hz is not None
                    unvoiced += 1
                    consecutive = 0
                    continue
                tonal += 1
                error = math.inf if hz is None else abs(1200 * math.log2(hz / truth))
                if hz is not None:
                    emitted += 1
                    octave += is_octave(error)
                    errors.append(error)
                hit += error <= 50
                consecutive = consecutive + 1 if error <= 25 else 0
                if consecutive == 2 and acquired is None:
                    acquired = round(1000 * (end / rate - 0.09), 4)
            scores[method] = dict(hit=hit, tonal=tonal, emitted=emitted, octave=octave,
                                  false=false, unvoiced=unvoiced, acquisition_ms=acquired,
                                  detected_error_p95_ct=float(np.percentile(errors, 95)) if errors else None)
            if profile:
                # Warm steady-frame inference separately from the timing pass.
                frame = rows[len(rows) // 2][0]
                args = (frame, rate, model) if method == "h1" else (frame[-width:], rate)
                tracemalloc.start()
                try:
                    call(*args)
                    peaks[method].append(tracemalloc.get_traced_memory()[1])
                finally:
                    tracemalloc.stop()
        output.append(dict(seed=seed, kind=kind, rate=rate, metrics=scores))
    profile_result = {m: dict(p50_us=float(np.median(costs[m])),
                              p95_us=float(np.percentile(costs[m], 95)),
                              peak_traced_bytes=max(peaks[m]))
                      for m in METHODS} if profile else {}
    return output, profile_result


def summarize(rows):
    totals = {}
    for method in METHODS:
        cells = [row["metrics"][method] for row in rows]
        counts = {k: sum(cell[k] for cell in cells)
                  for k in ("hit", "tonal", "emitted", "octave", "false", "unvoiced")}
        totals[method] = dict(**counts, correct=counts["hit"] / counts["tonal"],
                              coverage=counts["emitted"] / counts["tonal"])
    return totals


def compare(rows, totals):
    generator = np.random.default_rng(51004)
    draw = generator.integers(len(rows), size=(4096, len(rows)))
    gates = {}
    for reference in METHODS[:2]:
        counts = np.array([[r["metrics"]["h1"]["hit"] - r["metrics"][reference]["hit"],
                            r["metrics"]["h1"]["tonal"]] for r in rows])
        samples = counts[draw].sum(axis=1)
        ci = np.percentile(samples[:, 0] / samples[:, 1], [2.5, 97.5]).tolist()
        h, b = totals["h1"], totals[reference]
        delays = [(r["metrics"]["h1"]["acquisition_ms"], r["metrics"][reference]["acquisition_ms"])
                  for r in rows]
        # Reaching acquisition where the reference abstains is allowed. Both
        # missing carries no positive evidence; retain these counts in output.
        acquisition_pass = all(y is None or (x is not None and x <= y + 10.0001) for x, y in delays)
        tests = dict(primary=ci[0] > 0, coverage=h["coverage"] >= b["coverage"] - 0.01,
                     octave=h["octave"] <= b["octave"], false=h["false"] <= b["false"],
                     acquisition=acquisition_pass)
        gates[reference] = dict(delta=h["correct"] - b["correct"], paired_ci95=ci, checks=tests,
                                acquired_pairs=sum(x is not None and y is not None for x, y in delays),
                                passed=all(tests.values()))
    return gates


def main():
    training = frames("train")
    samples = [(x, 1200 * math.log2(truth / hz32))
               for _, _, _, rows in training for _, x, (_, hz32), truth, _ in rows
               if truth > 0 and hz32 is not None]
    x, y = zip(*samples)
    model = fit(np.asarray(x), np.asarray(y))
    # No hyperparameter selection or refit: validation is descriptive.
    validation, _ = score(frames("validation"), model)
    test, profile = score(frames("test"), model, profile=True)
    totals = summarize(test)
    gates = compare(test, totals)
    print(json.dumps(dict(train_count=len(samples), validation=summarize(validation),
                          test=totals, test_clips=test, gates=gates,
                          passed=all(g["passed"] for g in gates.values()),
                          offline_profile=profile, numpy=np.__version__,
                          python=sys.version.split()[0], platform=platform.platform()), indent=2))


if __name__ == "__main__":
    main()
