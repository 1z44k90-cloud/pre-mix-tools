"""Independent offline YIN-style F0 candidate for the PRE-MIX TOOLS lab."""
from dataclasses import dataclass
import math

import numpy as np

from f0_compare import MAX_HZ, MIN_HZ, MIN_RMS

CMNDF_THRESHOLD = 0.15


@dataclass(frozen=True)
class YinResult:
    hz: float | None
    score: float | None
    status: str


def fixed_lag_difference(samples: np.ndarray, max_lag: int) -> np.ndarray:
    """Compute sum((x[j] - x[j+lag])**2), with common comparison width."""
    width = len(samples) - max_lag
    anchor = samples[:width]
    fft_size = 1 << (len(samples) + width - 2).bit_length()
    full_spectrum = np.fft.rfft(samples, n=fft_size)
    anchor_spectrum = np.fft.rfft(anchor, n=fft_size)
    cross = np.fft.irfft(full_spectrum * anchor_spectrum.conj(), n=fft_size)[:max_lag + 1]
    energy = np.concatenate(([0.0], np.cumsum(np.square(samples))))
    shifted_energy = energy[width:] - energy[:max_lag + 1]
    difference = np.maximum(energy[width] + shifted_energy - 2 * cross, 0.0)
    difference[0] = 0.0
    return difference


def detect(frame, rate) -> YinResult:
    samples = np.asarray(frame, dtype=np.float64)
    min_lag = max(2, math.floor(rate / MAX_HZ))
    max_lag = math.ceil(rate / MIN_HZ)
    # One neighborhood sample above the range and at least two per comparison.
    if len(samples) < max_lag + 3 or max_lag <= min_lag:
        return YinResult(None, None, "insufficient_samples")
    if not np.all(np.isfinite(samples)):
        return YinResult(None, None, "nonfinite")
    samples = samples - samples.mean()
    if np.mean(np.square(samples)) < MIN_RMS ** 2:
        return YinResult(None, None, "below_rms_floor")

    difference = fixed_lag_difference(samples, max_lag + 1)
    cumulative = np.cumsum(difference[1:])
    cmndf = np.ones_like(difference)
    np.divide(difference[1:] * np.arange(1, len(difference)), cumulative,
              out=cmndf[1:], where=cumulative > 0.0)
    candidate = cmndf[min_lag:max_lag + 1]
    troughs = np.flatnonzero(
        (candidate <= CMNDF_THRESHOLD)
        & (candidate < cmndf[min_lag - 1:max_lag])
        & (candidate <= cmndf[min_lag + 1:max_lag + 2])
    )
    if not len(troughs):
        return YinResult(None, None, "no_trough_below_threshold")

    lag = int(troughs[0] + min_lag)
    left, center, right = difference[lag - 1:lag + 2]
    curvature = left - 2 * center + right
    adjustment = 0.5 * (left - right) / curvature if curvature > 0 else 0.0
    hz = rate / (lag + float(np.clip(adjustment, -0.5, 0.5)))
    if not MIN_HZ <= hz <= MAX_HZ:
        return YinResult(None, None, "interpolated_frequency_outside_range")
    return YinResult(float(hz), float(1.0 - cmndf[lag]), "voiced")


def yin(frame, rate):
    result = detect(frame, rate)
    return result.hz, result.score
