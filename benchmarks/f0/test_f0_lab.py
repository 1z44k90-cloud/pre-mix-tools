import math
import unittest
from f0_lab import estimate, fixture, measure


class F0LabTests(unittest.TestCase):
    def test_labels_and_phase(self):
        for rate in (44100, 48000):
            for kind in ("steady", "step", "vibrato"):
                audio, truth = fixture(kind, rate)
                self.assertEqual((len(audio), len(truth)), (rate, rate))
                phase = 0.37
                for i, (sample, hz) in enumerate(zip(audio, truth)):
                    expected = 220.0
                    if kind == "step" and i >= rate//2:
                        expected = 330.0
                    if kind == "vibrato":
                        expected *= 2 ** (35/1200 * math.sin(2*math.pi*6*i/rate))
                    self.assertAlmostEqual(hz, expected)
                    self.assertAlmostEqual(sample, 0.8*math.sin(phase), places=7)
                    phase += 2*math.pi*expected/rate

    def test_steady_and_unvoiced(self):
        self.assertIsNone(estimate([0.0]*1500, 48000))
        for rate in (44100, 48000):
            result = measure("steady", rate)
            self.assertEqual(result["voiced"], result["frames"])
            self.assertLess(result["max_ct"], 1)


if __name__ == "__main__":
    unittest.main()
