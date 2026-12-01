import unittest

import numpy as np

from f0_compare import RATES, autocorrelation
from h1_detector import features, fit, predict


class H1Tests(unittest.TestCase):
    def test_end_aligned_controls_and_phase(self):
        for rate in RATES:
            t = np.arange(round(.032 * rate)) / rate
            frame = np.sin(2*np.pi*213*t) + .4*np.sin(2*np.pi*426*t)
            vector, controls = features(frame, rate)
            self.assertEqual(controls, (
                autocorrelation(frame[-round(.024*rate):], rate)[0],
                autocorrelation(frame, rate)[0]))
            self.assertTrue(np.all(np.isfinite(vector)))
            self.assertLess(max(abs(vector[3:5])), .15)
            with self.assertRaises(ValueError):
                features(np.append(frame, 0.), rate)

    def test_silence_and_missing_pitch(self):
        vector, controls = features(np.zeros(1536), 48000)
        np.testing.assert_array_equal(vector, np.zeros(6))
        self.assertEqual(controls, (None, None))
        self.assertIsNone(predict(vector, None, None))

    def test_prediction_is_deterministic_and_bounded(self):
        X = np.random.default_rng(21).normal(size=(32, 6))
        y = X[:, 2] * 70
        first, second = fit(X, y), fit(X, y)
        for a, b in zip(first, second):
            np.testing.assert_array_equal(a, b)
        for vector in X:
            hz = predict(vector, 220., first)
            self.assertLessEqual(abs(1200*np.log2(hz/220)), 100.000001)
