"""H1 laboratory adaptation. One trailing frame, no state or learned voicing."""
import numpy as np

from f0_compare import autocorrelation

FEATURE_COUNT = 6
HIDDEN = 8


def features(frame, rate):
    """Return end-aligned features and both unchanged NACF control estimates."""
    frame = np.asarray(frame, dtype=np.float64)
    if frame.shape != (round(rate * .032),):
        raise ValueError("expected exactly 32 ms of causal history")
    short = frame[-round(rate * .024):]
    hz24, q24 = autocorrelation(short, rate)
    hz32, q32 = autocorrelation(frame, rate)
    values = np.zeros(FEATURE_COUNT)
    values[:2] = q24 or 0., q32 or 0.
    if hz32 is None:
        return values, (hz24, hz32)
    if hz24 is not None:
        values[2] = np.clip(12 * np.log2(hz24 / hz32), -2, 2)
    # Two trailing Hann spectra separated by 4 ms. Unwrap around the NACF
    # harmonic expectation. The prior resolves the phase-cycle ambiguity.
    shift = round(.004 * rate)
    length = len(short)
    taper = np.hanning(length)
    previous = np.fft.rfft(frame[-length-shift:-shift] * taper)
    current = np.fft.rfft(short * taper)
    magnitudes = np.abs(current)
    for harmonic in (1, 2):
        expected = harmonic * hz32
        index = int(round(expected * length / rate))
        if magnitudes[index] <= 1e-8 * max(1., magnitudes.max()):
            continue
        phase = np.angle(current[index] * previous[index].conjugate())
        cycles = expected * shift / rate
        measured = (phase / (2*np.pi) + round(cycles - phase / (2*np.pi))) * rate / shift
        if measured > 0:
            values[2 + harmonic] = np.clip(12*np.log2(measured / expected), -2, 2)
    band = max(1, round(4 * hz32 * length / rate))
    power = magnitudes ** 2
    values[5] = power[band:].sum() / (power.sum() + 1e-20)
    return values, (hz24, hz32)


def fit(X, targets):
    """Fixed random tanh hidden layer with a ridge-fitted output in cents."""
    X = np.asarray(X, dtype=float)
    y = np.asarray(targets, dtype=float)
    if X.ndim != 2 or X.shape != (len(y), FEATURE_COUNT) or not len(y):
        raise ValueError("expected nonempty aligned training data")
    mean = X.mean(axis=0)
    scale = np.maximum(X.std(axis=0), .01)
    random = np.random.default_rng(1401)
    weights = random.normal(0, .5, (FEATURE_COUNT, HIDDEN))
    bias = random.normal(0, .2, HIDDEN)
    hidden = np.tanh(((X - mean) / scale) @ weights + bias)
    design = np.column_stack([hidden, np.ones(len(y))])
    output = np.linalg.solve(design.T @ design + np.eye(HIDDEN + 1), design.T @ np.clip(y, -100, 100))
    return mean, scale, weights, bias, output


def predict(vector, hz32, model):
    if hz32 is None:
        return None
    mean, scale, weights, bias, output = model
    hidden = np.tanh(((vector - mean) / scale) @ weights + bias)
    correction = np.clip(hidden @ output[:-1] + output[-1], -100, 100)
    return float(hz32 * 2 ** (correction / 1200))
