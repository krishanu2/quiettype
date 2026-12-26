"""CPU-only IndicConformer CTC for six Indian languages."""

import json
import os
from pathlib import Path

import numpy as np

ROOT = Path(os.environ["LOCALAPPDATA"]) / "QuietType"
_current = None


def features(audio):
    from faster_whisper.feature_extractor import FeatureExtractor

    audio = np.array(audio, dtype="float32", copy=True)
    audio[1:] -= 0.97 * audio[:-1]
    windows = np.lib.stride_tricks.sliding_window_view(np.pad(audio, 256), 512)[::160]
    taper = np.pad(np.hanning(401)[:-1], 56)
    power = (abs(np.fft.rfft(windows * taper)) ** 2).astype("float32")
    filters = FeatureExtractor.get_mel_filters(16000, 512, 80)
    spec = np.log(filters @ power.T + 2**-24)
    return (
        (spec - spec.mean(1, keepdims=True))
        / (spec.std(1, ddof=1, keepdims=True) + 1e-5)
    ).astype("float32")


def load(lang):
    global _current
    if lang not in ("hi", "bn", "gu", "mr", "ta", "te"):
        raise ValueError("Unknown specialist language")
    if not _current or _current[0] != lang:
        import onnxruntime as ort

        _current = None
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
        vocab = json.loads((ROOT / (lang + ".json")).read_text(encoding="utf8"))
        model = ort.InferenceSession(
            str(ROOT / (lang + ".onnx")),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        _current = (lang, model, vocab)
    return _current[1:]


def transcribe(audio, lang):
    if len(audio) < 3200 or np.max(np.abs(audio)) < 0.002:
        return ""
    model, vocab = load(lang)
    mel = features(audio)
    scores = model.run(
        None,
        {"audio_signal": mel[None], "length": np.array([mel.shape[1]], dtype="int64")},
    )[0][0]
    tokens = scores.argmax(axis=-1)
    unique = tokens[np.r_[True, tokens[1:] != tokens[:-1]]]
    return (
        "".join(vocab[i] for i in unique if i < len(vocab))
        .replace("\u2581", " ")
        .strip()
    )


def release():
    global _current
    _current = None
