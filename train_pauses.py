"""Distil Silero frame decisions for the app's short preview windows."""

import io
import json
import sys
import tarfile
from pathlib import Path

import numpy as np
import soundfile as sf
from faster_whisper.vad import VadOptions, get_speech_timestamps

from pauses import features


def read(archive, number):
    with tarfile.open(archive) as t:
        for entry in t:
            if not entry.name.endswith(".wav"):
                continue
            audio, sr = sf.read(
                io.BytesIO(t.extractfile(entry).read()), dtype="float32"
            )
            assert sr == 16000
            vad = get_speech_timestamps(
                audio, VadOptions(min_silence_duration_ms=180, speech_pad_ms=40)
            )
            y = np.zeros(len(audio), dtype=np.float32)
            for item in vad:
                y[item["start"] : item["end"]] = 1
            n = len(audio) // 4000 * 4000
            x = np.vstack(
                [features(audio[i : min(n, i + 400000)]) for i in range(0, n, 400000)]
            )
            yield x, (y[:n].reshape(-1, 4000).mean(1) > 0.1).astype(int)
            number -= 1
            if not number:
                break


if __name__ == "__main__":
    from sklearn.linear_model import LogisticRegression

    root = Path(sys.argv[1])
    x, y = zip(*read(root / "bn40.gz", 2))
    clf = LogisticRegression(max_iter=500).fit(np.vstack(x), np.concatenate(y))
    np.save("pauses.npy", np.r_[clf.coef_[0], clf.intercept_[0]])
    x2, y2 = next(read(root / "bntest.gz", 1))
    quiet = clf.decision_function(x2) < -2
    result = dict(
        train_windows=sum(map(len, y)),
        test_windows=len(y2),
        quiet=int(quiet.sum()),
        teacher_quiet=int((y2 == 0).sum()),
        agreed_quiet=int((quiet & (y2 == 0)).sum()),
    )
    print(result)
    Path("pause_metrics.json").write_text(json.dumps(result, indent=2))
