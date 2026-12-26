"""Learn Hindi script to English term replacements from paired human speech."""

import io
import json
import re
import sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

import pyarrow.parquet as pq
import soundfile as sf

from benchmark import errors, words
from indic import transcribe


def stream(path, limit):
    counts = Counter()
    for block in pq.ParquetFile(path).iter_batches(batch_size=12):
        for row in block.to_pylist():
            speaker = row["speaker_id"]
            if counts[speaker] >= limit or row["count_english_words"] < 1:
                continue
            raw = row["audio"]["bytes"]
            a, sr = sf.read(io.BytesIO(raw), dtype="float32")
            if sr != 16000 or not 1.5 < len(a) / sr < 9:
                continue
            counts[speaker] += 1
            yield speaker, a, words(row["transcript"])


def run(root):
    pairs = defaultdict(Counter)
    speakers = set()
    total = 0
    for speaker, a, ref in stream(root / "mix.parquet", 7):
        speakers.add(speaker)
        hyp = words(transcribe(a, "hi"))
        for op, i, j, k, l in SequenceMatcher(
            None, hyp, ref, autojunk=False
        ).get_opcodes():
            if op == "replace" and j - i == l - k and j - i <= 3:
                for source, dest in zip(hyp[i:j], ref[k:l]):
                    if len(source) >= 3 and re.fullmatch("[a-z]{3,}", dest):
                        pairs[source][dest] += 1
        total += 1
        if total % 20 == 0:
            print("Train", total, flush=True)
    table = {}
    for key, votes in pairs.items():
        term, n = votes.most_common(1)[0]
        if n >= 2 and n / sum(votes.values()) >= 0.85:
            table[key] = term
    Path("hinglish.json").write_text(json.dumps(table, indent=2))
    metrics = dict(
        train=total,
        speakers=len(speakers),
        terms=len(table),
        test=0,
        words=0,
        errors=0,
        adapted=0,
    )
    held = set()
    for speaker, a, ref in stream(root / "mix_test.parquet", 2):
        if speaker in speakers:
            continue
        held.add(speaker)
        hyp = words(transcribe(a, "hi"))
        metrics["words"] += len(ref)
        metrics["test"] += 1
        metrics["errors"] += errors(ref, hyp)
        metrics["adapted"] += errors(ref, [table.get(w, w) for w in hyp])
    metrics["test_speakers"] = len(held)
    print(metrics)
    Path("mixed_metrics.json").write_text(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
