import unittest

from f0_adaptive import Observation, SCENARIOS, Selector, run_detector, synthesize


def moving_hz(index):
    return 220 * 2 ** (20 * index / 1200)


class AdaptiveTest(unittest.TestCase):
    def test_prior_outputs_only_and_recovery_exception(self):
        selector = Selector()
        for index in range(3):
            self.assertEqual(selector.choose(index), (32, None))
            selector.observe(Observation(moving_hz(index), 0.96))
        self.assertEqual(selector.choose(3), (24, "moving"))
        selector.observe(Observation(None, None))
        self.assertEqual(selector.choose(4), (32, "recovery"))
        for index in range(4, 7):
            self.assertEqual(selector.choose(index), (32, None))
            selector.observe(Observation(moving_hz(index), 0.96))
        self.assertEqual(selector.choose(7), (24, "moving"))

    def test_hysteresis_and_dwell_under_stable_pitch(self):
        selector = Selector()
        for index in range(3):
            selector.choose(index)
            selector.observe(Observation(moving_hz(index), 0.95))
        self.assertEqual(selector.choose(3), (24, "moving"))
        for index in range(3, 6):
            selector.observe(Observation(230, 0.95))
            if index < 5:
                self.assertEqual(selector.choose(index + 1), (24, None))
        self.assertEqual(selector.choose(6), (32, "steady"))
        self.assertEqual(selector.choose(7), (32, None))

    def test_future_prefix_invariance(self):
        for rate in (44100, 48000):
            audio, _ = synthesize(SCENARIOS[-4], rate)
            limit = rate // 2
            previous_only = run_detector(audio[:limit], rate, "adaptive")
            changed_future = run_detector(audio[:limit] + [0.0] * (rate - limit), rate, "adaptive")
            observed = [item for item in changed_future if item.end <= limit]
            self.assertEqual(
                [(item.end, item.center, item.window_ms, item.observation, item.switch_reason) for item in previous_only],
                [(item.end, item.center, item.window_ms, item.observation, item.switch_reason) for item in observed],
            )

    def test_one_estimator_call_per_hop_same_ends(self):
        for mode in ("fixed_24", "fixed_32", "adaptive"):
            calls = []

            def estimator(samples, rate):
                calls.append((len(samples), rate))
                return 220.0, 0.95

            result = run_detector([0.0] * 48000, 48000, mode, estimator)
            self.assertEqual(len(calls), len(result))
            self.assertEqual(len(result), 97)
            self.assertEqual(result[0].end, 1536)
            self.assertTrue(all(channels in (1152, 1536) for channels, _ in calls))


if __name__ == "__main__":
    unittest.main()
