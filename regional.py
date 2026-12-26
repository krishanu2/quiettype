"""A small regional language head on frozen multilingual Whisper Base features."""

from functools import lru_cache
from pathlib import Path

import numpy as np

CODES = "bn en gu hi mr ta te".split()


def representation(model, audio):
    mel = model.feature_extractor(audio[:96000])[:, :600]
    encoded = model.encode(mel)
    state = np.asarray(encoded)[0]
    posterior = {token[2:-2]: p for token, p in model.model.detect_language(encoded)[0]}
    return np.concatenate([state.mean(0), state.std(0)]), posterior


@lru_cache(maxsize=1)
def weights():
    with np.load(Path(__file__).with_name("regional.npz"), allow_pickle=False) as f:
        return dict(f)


def classify(features, posterior, params):
    x = (features - params["mean"]) / params["scale"]
    scores = x @ params["coef"]
    scores += 0.55 * np.log(np.maximum([posterior.get(k, 0) for k in CODES], 0.001))
    return CODES[int(scores.argmax())]


def detect(model, audio):
    if len(audio) < 16000:
        return None
    x, prior = representation(model, audio)
    return classify(x, prior, weights())
