"""Fit a time-frequency filter from multilingual synthesized speech."""

import ctypes as c
import json
import sys
import tarfile
from pathlib import Path

import espeakng_loader as loader
import numpy as np

from enhance import enhance, indices, spectrum
from lingual import ROWS

lib = loader.load_library()
rate = lib.espeak_Initialize(
    2, 0, str(Path(loader.get_data_path()).parent).encode(), 0x8000
)
if rate < 1:
    raise RuntimeError("Cannot load speech synthesizer")
chunks = []


@c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)
def receive(ptr, n, events):
    if n > 0:
        chunks.append(np.ctypeslib.as_array(ptr, (n,)).copy())
    return 0


lib.espeak_SetSynthCallback(receive)


def speech(text):
    chunks.clear()
    raw = text.encode("utf8") + b"\0"
    code = lib.espeak_Synth(raw, c.c_size_t(len(raw)), 0, 1, 0, 1, None, None)
    if code or not chunks:
        raise ValueError(code)
    data = np.concatenate(chunks).astype("float32") / 32768
    return np.interp(
        np.arange(0, len(data), rate / 16000), np.arange(len(data)), data
    ).astype("float32")[:96000]


rng = np.random.default_rng(42)


def mix(clean, i):
    noise = rng.normal(size=len(clean))
    if i % 3 == 1:
        noise = np.convolve(noise, np.ones(15), mode="same")
    if i % 3 == 2:
        noise += 3 * np.sin(
            np.arange(len(noise)) * 2 * np.pi * rng.uniform(48, 170) / 16000
        )
    noise *= clean.std() / max(noise.std(), 1e-8) * 10 ** (-rng.uniform(0, 18) / 20)
    return (clean + noise).astype("float32")


def run(archive):
    data = {}
    with tarfile.open(archive) as src:
        for item in src:
            if item.name.endswith((".dev", ".devtest")):
                data[Path(item.name).name] = (
                    src.extractfile(item).read().decode().splitlines()
                )
    num = np.zeros(1024)
    den = np.zeros(1024)
    langs = []
    count = 0
    for split in ("dev", "devtest"):
        scores = []
        for code, _, ds in ROWS:
            if (
                code in ("fo", "my")
                or ds == "-"
                or lib.espeak_SetVoiceByName(code.encode()) != 0
            ):
                continue
            print(split, code, flush=True)
            if split == "dev":
                langs.append(code)
            for i, text in enumerate(
                data[ds + "." + split][: 6 if split == "dev" else 3]
            ):
                clean = speech(text)
                if clean.std() < 0.001:
                    continue
                noisy = mix(clean, i)
                if split == "dev":
                    x = spectrum(noisy)
                    y = spectrum(clean)
                    power = abs(x) ** 2
                    ids = indices(power).ravel()
                    num += np.bincount(
                        ids, weights=(y * x.conj()).real.ravel(), minlength=1024
                    )
                    den += np.bincount(ids, weights=power.ravel(), minlength=1024)
                    count += 1
                else:
                    result = enhance(noisy)
                    scores.append(
                        float(
                            10
                            * np.log10(
                                np.mean((noisy - clean) ** 2)
                                / np.mean((result - clean) ** 2)
                            )
                        )
                    )
        if split == "dev":
            np.save(
                "noise_gain.npy",
                np.clip((num + 1) / (den + 1), 0.15, 1).astype("float32"),
            )
            print("trained", count, len(langs), flush=True)
    report = dict(
        voices=langs,
        train=count,
        test=len(scores),
        median_snr_gain_db=float(np.median(scores)),
        improved=sum(x > 0 for x in scores),
    )
    print(report)
    Path("noise_metrics.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    run(sys.argv[1])
