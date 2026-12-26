"""Evaluate separately selected Indic speech models, with known language."""

import json
import sys
from pathlib import Path

import soundfile as sf

from benchmark import errors, words
from indic import transcribe


def run(root):
    scores = {}
    for code in ["gu", "mr", "ta", "te", "hi", "bn"]:
        total = miss = 0
        scores[code] = {}
        for i, file in enumerate(sorted(root.glob(code + "_*/test/*.wav"))):
            a, _ = sf.read(file, dtype="float32")
            hyp = transcribe(a, code)
            ref = file.with_suffix(".txt").read_text(encoding="utf8")
            total += len(words(ref))
            miss += errors(words(ref), words(hyp))
            if i == 2 or i == 11:
                print(code, i + 1, total, miss, flush=True)
                scores[code][i + 1] = dict(words=total, errors=miss)
                Path("indic_metrics.json").write_text(json.dumps(scores, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
