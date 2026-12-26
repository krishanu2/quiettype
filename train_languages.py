"""Train on the FLORES-200 development split and evaluate on devtest."""

import hashlib
import json
import sys
import tarfile
from pathlib import Path

import numpy as np

from lingual import BINS, CODES, ROWS, features, predict


def train(archive):
    with archive.open("rb") as f:
        if (
            hashlib.file_digest(f, "sha256").hexdigest()
            != "b8b0b76783024b85797e5cc75064eb83fc5288b41e9654dabc7be6ae944011f6"
        ):
            raise ValueError("Expected the original FLORES-200 archive")
    files = {}
    with tarfile.open(archive) as src:
        for item in src:
            if item.name.endswith((".dev", ".devtest")):
                files[Path(item.name).name] = src.extractfile(item).read()
    freq = np.empty((len(CODES), BINS), dtype=np.float32)
    total = 0
    test = {}
    for code, name, dataset in ROWS:
        if code not in CODES:
            continue
        lines = files[dataset + ".dev"].decode().splitlines()
        total += len(lines)
        ids = [i for line in lines for i in features(line)]
        freq[CODES.index(code)] = np.bincount(ids, minlength=BINS)
        test[code] = files[dataset + ".devtest"].decode().splitlines()
    # Smoothed multinomial naive Bayes with a shared background distribution.
    background = (freq.sum(axis=0) + 1) / (freq.sum() + BINS)
    weights = np.log(
        (freq + 0.25) / (freq.sum(axis=1, keepdims=True) + 0.25 * BINS) / background
    )
    np.savez_compressed(
        Path(__file__).with_name("languages.npz"),
        weights=weights.T.copy().astype("float16"),
        codes=CODES,
    )
    print("Trained", total, len(CODES), flush=True)
    metrics = {}
    for code, lines in test.items():
        preds = [predict(line) for line in lines]
        metrics[code] = dict(
            count=len(lines),
            correct=sum(label == code for label, _ in preds),
            accepted=sum(margin >= 0.25 for _, margin in preds),
            accepted_correct=sum(
                label == code and margin >= 0.25 for label, margin in preds
            ),
        )
    result = dict(training_sentences=total, languages=len(CODES), test=metrics)
    Path("language_metrics.json").write_text(json.dumps(result, indent=2))
    print({k: sum(m[k] for m in metrics.values()) for k in metrics["en"]})


if __name__ == "__main__":
    train(Path(sys.argv[1]))
