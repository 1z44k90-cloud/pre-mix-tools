import math
import unittest

from f0_compare import (
    ORIGINAL, RATES, WINDOW_SECONDS, absolute_error, autocorrelation, fixture,
    measure, original_baseline,
)
from f0_lab import measure as original_measure


class BenchmarkTest(unittest.TestCase):
    def test_original_baseline_is_exact_on_the_original_582_frames(self):
        frame_count = 0
        for rate in RATES:
            for signal in ORIGINAL:
                with self.subTest(rate=rate, signal=signal):
                    before = original_measure(signal, rate)
                    after = measure(original_baseline, signal, rate)
                    self.assertEqual(after["frame_count"], before["frames"])
                    self.assertEqual(after["voiced_estimates"], before["voiced"])
                    self.assertEqual(after["p95_absolute_cents"], before["p95_ct"])
                    self.assertEqual(after["max_absolute_cents"], before["max_ct"])
                    self.assertEqual(after["step_acquisition_ms"], before["step_acquisition_ms"])
                    frame_count += before["frames"]
        self.assertEqual(frame_count, 582)

    def test_sparse_and_low_harmonic_inputs(self):
        for rate in RATES:
            for signal in ("weak_fundamental", "missing_fundamental"):
                with self.subTest(rate=rate, signal=signal):
                    row = measure(autocorrelation, signal, rate)
                    self.assertEqual(row["voiced_coverage"], 1.0)
                    self.assertEqual(row["octave_errors"], 0)
                    self.assertLess(row["p95_absolute_cents"], 1.0)

    def test_unvoiced_reference(self):
        for rate in RATES:
            for signal in ("silence", "white_noise"):
                with self.subTest(rate=rate, signal=signal):
                    row = measure(autocorrelation, signal, rate)
                    self.assertEqual(row["unvoiced_frames"], 97)
                    self.assertEqual(row["unvoiced_false_positives"], 0)
                    self.assertIsNone(row["voiced_coverage"])

    def test_single_tones_across_search_band(self):
        for rate in RATES:
            for hz in (63.0, 82.41, 440.0, 790.0):
                with self.subTest(rate=rate, hz=hz):
                    frame = [
                        0.4 + 0.25 * math.sin(math.tau * hz * n / rate + 1.3)
                        for n in range(round(rate * WINDOW_SECONDS))
                    ]
                    found, score = autocorrelation(frame, rate)
                    self.assertLess(absolute_error(found, hz), 1.0)
                    self.assertGreater(score, 0.98)

    def test_bad_or_empty_frame(self):
        for frame in ([], [0.25] * 1536, [float("nan")] * 1536):
            self.assertEqual(autocorrelation(frame, 48000), (None, None))


if __name__ == "__main__":
    unittest.main()
