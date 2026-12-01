import math
import unittest

import numpy as np

from f0_compare import RATES, WINDOW_SECONDS, autocorrelation, fixture, measure
from f0_vowel_glides import frames
from f0_yin import detect, fixed_lag_difference
from f0_yin_compare import DETECTORS, paired_rows, summarize_pr11


class YinTest(unittest.TestCase):
    def test_fft_difference_matches_direct_fixed_window(self):
        samples = np.random.default_rng(1047).uniform(-0.9, 0.9, size=239)
        lag_limit = 67
        width = len(samples) - lag_limit
        expected = np.array([
            np.square(samples[:width] - samples[lag:lag + width]).sum()
            for lag in range(lag_limit + 1)
        ])
        np.testing.assert_allclose(fixed_lag_difference(samples, lag_limit), expected,
                                   rtol=1e-12, atol=1e-12)

    def test_pitch_range_interior_and_subsample_period(self):
        for rate in RATES:
            for frequency in (63.0, 82.41, 220.0, 790.0):
                with self.subTest(rate=rate, frequency=frequency):
                    frame = [.2 + .5 * math.sin(math.tau * frequency * n / rate + .7)
                             for n in range(round(rate * WINDOW_SECONDS))]
                    result = detect(frame, rate)
                    self.assertEqual(result.status, "voiced")
                    self.assertLess(abs(1200 * math.log2(result.hz / frequency)), 1.0)
                    self.assertGreater(result.score, 0.99)

    def test_harmonics_select_fundamental_and_noise_abstains(self):
        for rate in RATES:
            for case in ("weak_fundamental", "missing_fundamental", "white_noise"):
                with self.subTest(rate=rate, case=case):
                    audio, _ = fixture(case, rate)
                    selected = next(frames(audio, rate))
                    result = detect(selected.samples, rate)
                    if case == "white_noise":
                        self.assertEqual(result.status, "no_trough_below_threshold")
                        self.assertIsNone(result.hz)
                        self.assertIsNone(result.score)
                    else:
                        self.assertEqual(result.status, "voiced")
                        self.assertAlmostEqual(result.hz, 220.0, delta=0.2)

    def test_rejection_reason_is_explicit(self):
        self.assertEqual(detect([0.0] * 100, 48000).status, "insufficient_samples")
        self.assertEqual(detect([float("nan")] * 1536, 48000).status, "nonfinite")
        self.assertEqual(detect([0.4] * 1536, 48000).status, "below_rms_floor")

    def test_paired_corpus_dimensions(self):
        all_rows = list(paired_rows())
        self.assertEqual(len(all_rows), 84)
        for first, second in zip(all_rows[::2], all_rows[1::2]):
            self.assertEqual(first["corpus"], second["corpus"])
            self.assertEqual(first["scenario"], second["scenario"])
            self.assertEqual(first["sample_rate_hz"], second["sample_rate_hz"])
            self.assertEqual(first["frames"], second["frames"])
            self.assertEqual(second["frames"], sum(second["yin_status_counts"].values()))
        self.assertEqual(sum(row["frames"] for row in all_rows[::2]), 4074)

    def test_preserves_pr11_nacf_metrics_and_timing(self):
        for rate in RATES:
            audio, truth = fixture("step", rate)
            inputs = tuple(frames(audio, rate))
            previous = measure(autocorrelation, "step", rate)
            now = summarize_pr11(DETECTORS[0], "step", rate, truth, inputs)
            for new_key, old_key in (
                ("frames", "frame_count"),
                ("voiced_estimates", "voiced_estimates"),
                ("center_p95_absolute_cents", "p95_absolute_cents"),
                ("center_max_absolute_cents", "max_absolute_cents"),
                ("step_acquisition_ms", "step_acquisition_ms"),
            ):
                self.assertEqual(now[new_key], previous[old_key])


if __name__ == "__main__":
    unittest.main()
