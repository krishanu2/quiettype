import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel

from benchmark import errors, words
from regional import CODES, classify, representation


def run(folder):
    model = WhisperModel(
        "base", device="cpu", compute_type="int8", local_files_only=True, cpu_threads=4
    )
    metrics = {}
    for split in ["train", "test"]:
        data = []
        for code in CODES:
            for file in sorted(folder.glob(f"{code}_*/{split}/*.wav")):
                audio, rate = sf.read(file, dtype="float32")
                assert rate == 16000
                x, prior = representation(model, audio)
                data.append((code, x, prior, file))
            print(split, code, len(data), flush=True)
        if split == "train":
            x = np.array([row[1] for row in data], dtype=np.float64)
            y = np.eye(len(CODES))[[CODES.index(row[0]) for row in data]]
            mean = x.mean(0)
            scale = x.std(0) + 1e-5
            x = (x - mean) / scale
            # Regularized least squares in the dual, shared across classes.
            coef = 6 * x.T @ np.linalg.solve(x @ x.T + 100 * np.eye(len(x)), y)
            params = dict(mean=mean, scale=scale, coef=coef)
            np.savez_compressed("regional.npz", **params)
            metrics["train"] = len(data)
        else:
            decisions = []
            for code, x, prior, file in data:
                a = max(prior, key=prior.get)
                b = classify(x, prior, params)
                decisions.append((code, a, b, file))
                report = metrics.setdefault(code, dict(n=0, whisper=0, regional=0))
                report["n"] += 1
                report["whisper"] += int(a == code)
                report["regional"] += int(b == code)
            print(metrics, flush=True)
            Path("regional_metrics.json").write_text(json.dumps(metrics, indent=2))
            # Compare identical decoder settings on the first three clips per language.
            for code in CODES:
                totals = dict(words=0, base_errors=0, regional_errors=0)
                for _, _, b, file in [d for d in decisions if d[0] == code][:3]:
                    audio, _ = sf.read(file, dtype="float32")
                    ref = words(file.with_suffix(".txt").read_text(encoding="utf8"))
                    totals["words"] += len(ref)
                    parts, info = model.transcribe(
                        audio,
                        beam_size=2,
                        vad_filter=True,
                        condition_on_previous_text=False,
                        temperature=0,
                    )
                    hyp = words(" ".join(p.text for p in parts))
                    totals["base_errors"] += errors(ref, hyp)
                    if info.language != b:
                        parts, _ = model.transcribe(
                            audio,
                            language=b,
                            beam_size=2,
                            vad_filter=True,
                            condition_on_previous_text=False,
                            temperature=0,
                        )
                        hyp = words(" ".join(p.text for p in parts))
                    totals["regional_errors"] += errors(ref, hyp)
                print(code, totals, flush=True)
                metrics[code].update(totals)
                Path("regional_metrics.json").write_text(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
