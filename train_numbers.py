import io
import json
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
import soundfile as sf

from spoken_numbers import LABELS, extract, predict


def samples(path):
    for batch in pq.ParquetFile(path).iter_batches(batch_size=16):
        for row in batch.to_pylist():
            a, sr = sf.read(io.BytesIO(row["audio"]["bytes"]), dtype="float32")
            if a.ndim > 1:
                a = a.mean(axis=1)
            yield (
                np.interp(
                    np.arange(0, len(a), sr / 16000), np.arange(len(a)), a
                ).astype("float32"),
                LABELS.index(row["label"]),
            )


def run(folder):
    features = []
    labels = []
    rng = np.random.default_rng(2026)
    for a, label in samples(folder / "digits.parquet"):
        features.append(extract(a))
        labels.append(label)
        # Vary speed, onset and the amount of hiss.
        speed = rng.uniform(0.84, 1.21)
        fast = np.interp(np.arange(0, len(a), speed), np.arange(len(a)), a)
        features.append(
            extract(
                fast + rng.normal(size=len(fast)) * a.std() * rng.uniform(0.005, 0.09)
            )
        )
        labels.append(label)
    x = np.stack(features)
    import torch
    from torch import nn

    torch.manual_seed(2026)
    torch.set_num_threads(3)
    layers = [nn.Conv2d(i, o, 3, padding=1) for i, o in [(1, 10), (10, 20), (20, 32)]]
    head = nn.Linear(7 * 4 * 32, 10)
    model = nn.Sequential(
        *[m for conv in layers for m in (conv, nn.ReLU(), nn.MaxPool2d(2))],
        nn.Flatten(),
        nn.Dropout(0.25),
        head,
    )
    opt = torch.optim.AdamW(model.parameters(), lr=0.002)
    inp = torch.from_numpy(x[:, None])
    target = torch.tensor(labels, dtype=torch.long)
    for epoch in range(20):
        if epoch == 15:
            opt.param_groups[0]["lr"] = 0.0006
        for idx in torch.randperm(len(inp)).split(64):
            batch = inp[idx].clone()
            start = int(rng.integers(0, 53))
            batch[:, :, start : start + 3] = 0
            opt.zero_grad()
            loss = nn.functional.cross_entropy(model(batch), target[idx])
            loss.backward()
            opt.step()
        if epoch % 4 == 3:
            print(epoch, loss.item(), flush=True)
    params = {
        f"{i}.{k}": v.detach().numpy()
        for i, m in [*enumerate(layers), ("head", head)]
        for k, v in m.state_dict().items()
    }
    model.eval()
    assert np.allclose(
        predict(x[:5], params),
        torch.softmax(model(inp[:5]), 1).detach().numpy(),
        atol=0.0001,
    )
    np.savez_compressed("numbers.npz", **params)
    report = {"training_clips": len(x) // 2}
    test = list(samples(folder / "digits_test.parquet"))
    for name, speed, noise in [("normal", 1, 0), ("fast", 1.25, 0), ("noisy", 1, 0.15)]:
        examples = []
        for a, label in test:
            b = np.interp(np.arange(0, len(a), speed), np.arange(len(a)), a)
            examples.append(extract(b + rng.normal(size=len(b)) * a.std() * noise))
        scores = np.vstack(
            [
                predict(np.stack(examples[j : j + 16]), params)
                for j in range(0, len(examples), 16)
            ]
        )
        correct = scores.argmax(1) == np.array([t for _, t in test])
        order = np.sort(scores, axis=1)
        keep = order[:, -1] - order[:, -2] >= 0.50
        report[name] = dict(
            total=len(test),
            correct=int(correct.sum()),
            accepted=int(keep.sum()),
            accepted_correct=int(correct[keep].sum()),
        )
    Path("number_metrics.json").write_text(json.dumps(report, indent=2))
    print(report)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
