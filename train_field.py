"""Learn a conservative gain table from speech mixed with recorded environments."""

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

from enhance import enhance, indices, spectrum


def run(folder):
    rng = np.random.default_rng(135)
    num = np.zeros(1024)
    den = np.zeros(1024)
    report = {}
    for split, places in [
        ("train", ["OOFFICE", "STRAFFIC"]),
        ("test", ["DKITCHEN", "TBUS"]),
    ]:
        noise = [
            sf.read(folder / (name + ".wav"), dtype="float32")[0] for name in places
        ]
        scores = []
        paths = sorted((folder / "fleurs").glob("*/" + split + "/*.wav"))
        for i, p in enumerate(paths):
            speech, sr = sf.read(p, dtype="float32", frames=48000)
            assert sr == 16000
            background = noise[i % 2]
            start = rng.integers(0, len(background) - len(speech))
            segment = background[start : start + len(speech)]
            add = (
                segment
                * speech.std()
                / max(segment.std(), 1e-6)
                * 10 ** (-rng.uniform(0, 20) / 20)
            )
            mixture = speech + add
            if split == "train":
                x = spectrum(mixture)
                y = spectrum(speech)
                power = abs(x) ** 2
                ids = indices(power).ravel()
                num += np.bincount(
                    ids, weights=(y * x.conj()).real.ravel(), minlength=1024
                )
                den += np.bincount(ids, weights=power.ravel(), minlength=1024)
            else:
                result = enhance(mixture, real=True)
                scores.append(
                    float(
                        10 * np.log10(np.mean(add**2) / np.mean((result - speech) ** 2))
                    )
                )
        if split == "train":
            np.save(
                "field_gain.npy",
                np.clip((num + 1) / (den + 1), 0.45, 1).astype("float32"),
            )
            report["train"] = len(paths)
        else:
            report.update(
                test=len(scores),
                median_db=float(np.median(scores)),
                improved=sum(v > 0 for v in scores),
            )
    Path("field_metrics.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
