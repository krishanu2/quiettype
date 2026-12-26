import json
import sys
from pathlib import Path

import soundfile as sf

import quiettype as q
from benchmark import errors, words

if __name__ == "__main__":
    q.profile = {"dictionary": "", "pack": "General", "speech": "base"}
    q.load()
    q.profile = {"dictionary": "", "pack": "General"}
    stats = {}
    for c in ["bn", "en", "gu", "hi", "mr", "ta", "te"]:
        total = miss = 0
        for path in sorted(Path(sys.argv[1]).glob(c + "_*/test/*.wav"))[:3]:
            a, _ = sf.read(path, dtype="float32")
            ref = words(path.with_suffix(".txt").read_text(encoding="utf8"))
            output = words(q.decode(a, "regional", False))
            total += len(ref)
            miss += errors(ref, output)
        stats[c] = dict(words=total, errors=miss)
        print(c, stats[c], flush=True)
        Path("routing_metrics.json").write_text(json.dumps(stats, indent=2))
