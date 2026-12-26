"""Local speech enhancement with a learned gain table."""

from functools import lru_cache
from pathlib import Path

import numpy as np

N = 512
HOP = N // 2
WINDOW = np.sqrt(np.hanning(N)).astype("float32")


def spectrum(samples):
    padded = np.pad(samples, (HOP, N))
    frames = np.lib.stride_tricks.sliding_window_view(padded, N)[::HOP]
    return np.fft.rfft(frames * WINDOW)


def indices(power):
    # Low percentile estimates stationary noise independently in each band.
    floor = np.percentile(power, 12, axis=0) + 1e-10
    ratio = power / floor
    smooth = np.pad(ratio, ((1, 1), (0, 0)), mode="edge")
    local = (smooth[:-2] + smooth[1:-1] + smooth[2:]) / 3

    def bin_id(feature):
        return np.clip(5 * np.log10(feature + 1e-8) + 8, 0, 31).astype("int32")

    return bin_id(ratio) * 32 + bin_id(local)


@lru_cache(maxsize=1)
def gains(real=False):
    return np.load(
        Path(__file__).with_name("field_gain.npy" if real else "noise_gain.npy"),
        allow_pickle=False,
    )


def enhance(samples, real=False):
    if len(samples) < 8000:
        return samples
    spec = spectrum(samples)
    gain = gains(real)[indices(abs(spec) ** 2)]
    enhanced = np.fft.irfft(spec * gain) * WINDOW
    result = np.zeros((len(spec) + 1) * HOP, dtype="float32")
    result[:-HOP] += enhanced[:, :HOP].ravel()
    result[HOP:] += enhanced[:, HOP:].ravel()
    return result[HOP : HOP + len(samples)]
