"""Learn and detect low-risk preview boundaries from 250 ms of recent audio."""

from functools import lru_cache
from pathlib import Path

import numpy as np


def features(samples):
    x = samples.reshape(-1, 10, 400)
    power = (x * x).mean(-1)
    spec = np.abs(np.fft.rfft(x * np.hanning(400), axis=2)) ** 2
    bands = spec[:, :, :200].reshape(-1, 10, 10, 20).mean(-1)
    ratios = np.log10((bands + 1e-10) / (bands.mean(-1, keepdims=True) + 1e-10))
    level = np.log10(power + 1e-10)
    return np.column_stack(
        (ratios.mean(1), ratios.std(1), level.mean(1), level.max(1), level.std(1))
    )


@lru_cache(maxsize=1)
def params():
    return np.load(Path(__file__).with_name("pauses.npy"), allow_pickle=False)


def quiet(blocks):
    if not blocks:
        return True
    tail = []
    length = 0
    for block in reversed(blocks):
        tail.append(block)
        length += len(block)
        if length >= 4000:
            break
    if length < 4000:
        return False
    x = np.concatenate(tail[::-1])[-4000:]
    if abs(x).max() < 0.002:
        return True
    w = params()
    return bool(features(x)[0] @ w[:-1] + w[-1] < -2)
