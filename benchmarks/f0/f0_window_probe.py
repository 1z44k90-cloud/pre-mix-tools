"""Paired window-length probe. Compare at identical causal release samples."""
import json
from collections import defaultdict

from f0_compare import RATES, autocorrelation
from f0_vowel_glides import GLIDE_END, GLIDE_START, SCENARIOS, cents, frames, p95_rounded, synthesize


def probe():
    grouped = defaultdict(list)
    for rate in RATES:
        for scenario in SCENARIOS:
            audio, truth = synthesize(scenario, rate)
            for frame in frames(audio, rate):
                end = frame.end_sample_exclusive
                if scenario.is_glide and not (
                    frame.center_sample >= round(GLIDE_START * rate)
                    and end - 1 < round(GLIDE_END * rate)
                ):
                    continue
                group = scenario.kind if scenario.is_glide else f"steady_{scenario.start_hz:g}"
                for duration in (24, 32):
                    width = round(rate * duration / 1000)
                    hz, _ = autocorrelation(frame.samples[-width:], rate)
                    error = abs(cents(hz, truth[end-1])) if hz is not None else None
                    grouped[group, duration].append(error)
    for (group, duration), errors in grouped.items():
        emitted = [e for e in errors if e is not None]
        yield dict(group=group, window_ms=duration, frames=len(errors),
                   emitted=len(emitted), correct_50=sum(e <= 50 for e in emitted),
                   end_p95_ct=p95_rounded(emitted))


if __name__ == "__main__":
    print(json.dumps(list(probe()), indent=2))
