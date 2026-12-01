import unittest

import numpy as np

from f0_vowel_glides import (
    DETECTORS,
    GLIDE_END,
    GLIDE_START,
    REGISTERS_HZ,
    RATES,
    SCENARIOS,
    Detector,
    Frame,
    frames,
    summarize,
    synthesize,
)


class VowelGlideLabTest(unittest.TestCase):
    def test_corpus_coverage_and_reproducibility(self):
        self.assertEqual(len(SCENARIOS), 14)
        self.assertEqual({item.start_hz for item in SCENARIOS if not item.is_glide},
                         set(REGISTERS_HZ))
        for rate in RATES:
            for scenario in SCENARIOS:
                with self.subTest(rate=rate, scenario=scenario):
                    audio, truth = synthesize(scenario, rate)
                    self.assertEqual(len(audio), rate)
                    self.assertTrue(np.isfinite(audio).all())
                    self.assertAlmostEqual(np.max(np.abs(audio)), 0.75)
                    self.assertEqual(len(tuple(frames(audio, rate))), 97)
                    self.assertAlmostEqual(truth[round(GLIDE_START * rate)], scenario.start_hz)
                    self.assertAlmostEqual(truth[round(GLIDE_END * rate)], scenario.end_hz)
                    if scenario.kind == "glide_up":
                        self.assertTrue((np.diff(truth) >= 0).all())
                    elif scenario.kind == "glide_down":
                        self.assertTrue((np.diff(truth) <= 0).all())
        a, truth = synthesize(SCENARIOS[0], RATES[0])
        b, repeated_truth = synthesize(SCENARIOS[0], RATES[0])
        np.testing.assert_array_equal(a, b)
        np.testing.assert_array_equal(truth, repeated_truth)

    def test_model_candidates_can_swap_on_identical_read_only_frame(self):
        frame = Frame((0.25,) * 1536, 48000, 1536)
        received = []

        def known(samples, sample_rate):
            received.append((samples, sample_rate))
            return 220.0, 0.95

        for detector in (Detector("first", known, "example"),
                         Detector("second", known, "example")):
            resulting = detector.estimate(frame)
            self.assertEqual(resulting.hz, 220.0)
            self.assertEqual(resulting.center_sample, 768)
            self.assertEqual(resulting.end_sample_exclusive, 1536)
            self.assertEqual(resulting.available_at_ms, 32)
            self.assertEqual(resulting.confidence_score, 0.95)
            self.assertEqual(resulting.confidence_kind, "example")
            self.assertGreaterEqual(resulting.compute_us, 0)
        self.assertIs(received[0][0], received[1][0])

    def test_frames_consume_only_available_samples(self):
        capture = tuple(frames(list(range(2000)), 48000))
        self.assertEqual(capture[0].samples, tuple(range(1536)))
        self.assertEqual(capture[0].end_sample_exclusive, 1536)
        self.assertEqual(capture[0].center_sample, 768)
        self.assertEqual(len(capture), 1)

    def test_glide_metrics_and_raw_confidence_semantics(self):
        for scenario in SCENARIOS[-2:]:
            for rate in RATES:
                audio, truth = synthesize(scenario, rate)
                same_frames = tuple(frames(audio.tolist(), rate))
                baseline, ncf = [
                    summarize(detector, scenario, rate, truth, same_frames)
                    for detector in DETECTORS
                ]
                self.assertEqual(baseline["frames"], ncf["frames"])
                self.assertEqual(baseline["active_glide_frames"], ncf["active_glide_frames"])
                self.assertIsNone(baseline["confidence_median_on_emission"])
                self.assertGreaterEqual(ncf["confidence_median_on_emission"], 0.75)
                self.assertGreater(ncf["active_glide_lag_eligible_frames"], 0)
                self.assertIsNotNone(ncf["end_acquisition_2_consecutive_frames_ms"])


if __name__ == "__main__":
    unittest.main()
