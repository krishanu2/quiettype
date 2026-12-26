"""Closed-set recognition for single spoken Indian-English numbers."""

from functools import lru_cache
from pathlib import Path

import numpy as np

LABELS = "one two three four five six seven eight nine ten".split()


@lru_cache(maxsize=1)
def filters():
    hz = 700 * (10 ** (np.linspace(0, 2595 * np.log10(1 + 7800 / 700), 35) / 2595) - 1)
    f = np.fft.rfftfreq(512, 1 / 16000)[:, None]
    return np.maximum(
        0,
        np.minimum(
            (f - hz[:-2]) / (hz[1:-1] - hz[:-2]), (hz[2:] - f) / (hz[2:] - hz[1:-1])
        ),
    ).astype("float32")


def extract(audio):
    samples = audio.astype("float32")
    samples = samples - samples.mean()
    samples = np.pad(samples, (200, 200))
    frames = np.lib.stride_tricks.sliding_window_view(samples, 400)[::160]
    power = np.mean(frames**2, axis=1)
    mask = np.flatnonzero(power > power.max() * 0.009)
    if not len(mask):
        raise ValueError("No speech detected")
    frames = frames[max(0, mask[0] - 4) : mask[-1] + 6]
    spec = np.abs(np.fft.rfft(frames * np.hanning(400).astype("float32"), 512)) ** 2
    mel = spec @ filters()
    features = np.log(mel + mel.max() * 1e-6 + 1e-14)
    features -= features.mean(axis=1, keepdims=True)
    samples = np.linspace(0, len(features) - 1, 56)
    indices = samples.astype(int)
    part = (samples - indices)[:, None]
    aligned = (1 - part) * features[indices] + part * features[
        np.minimum(indices + 1, len(features) - 1)
    ]
    return aligned.astype("float32") / 4


@lru_cache(maxsize=1)
def params():
    with np.load(Path(__file__).with_name("numbers.npz"), allow_pickle=False) as src:
        return dict(src)


def predict(features, p):
    x = features[:, None, :, :]
    for i in range(3):
        w = p[f"{i}.weight"]
        b = p[f"{i}.bias"]
        patches = np.lib.stride_tricks.sliding_window_view(
            np.pad(x, ((0, 0), (0, 0), (1, 1), (1, 1))), (3, 3), axis=(2, 3)
        )
        conv = (
            np.einsum("bchwkl,ockl->bohw", patches, w, optimize=True)
            + b[None, :, None, None]
        )
        h, t = conv.shape[-2:]
        x = np.maximum(
            0,
            conv[:, :, : h // 2 * 2, : t // 2 * 2]
            .reshape(len(x), len(w), h // 2, 2, t // 2, 2)
            .max(axis=(3, 5)),
        )
    logits = x.reshape(len(x), -1) @ p["head.weight"].T + p["head.bias"]
    y = np.exp(logits - logits.max(axis=1, keepdims=True))
    return y / y.sum(axis=1, keepdims=True)


def recognize(audio):
    if len(audio) > 16000 * 5:
        raise ValueError("Numbers mode expects one number, one through ten.")
    scores = predict(extract(audio)[None, :], params())[0]
    top = scores.argsort()[-2:]
    if scores[top[-1]] - scores[top[-2]] < 0.50:
        raise ValueError("Uncertain number. Repeat a single number from one to ten.")
    return str(int(top[-1]) + 1)
