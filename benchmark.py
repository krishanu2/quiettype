"""Evaluate local dictation on paired WAV and reference text files."""

import os
import sys
import time
import unicodedata
import wave
from pathlib import Path

import studio


def words(text):
    text = unicodedata.normalize("NFC", text.casefold())
    return "".join(
        " " if unicodedata.category(c).startswith("P") else c for c in text
    ).split()


def errors(reference, actual):
    row = list(range(len(actual) + 1))
    for i, a in enumerate(reference, 1):
        new = [i]
        for j, b in enumerate(actual, 1):
            new.append(min(row[j] + 1, new[-1] + 1, row[j - 1] + int(a != b)))
        row = new
    return row[-1]


def audio(path):
    import numpy as np

    with wave.open(str(path), "rb") as wav:
        if wav.getsampwidth() != 2:
            raise ValueError("Use 16-bit PCM WAV files")
        samples = (
            np.frombuffer(wav.readframes(wav.getnframes()), dtype="<i2")
            .reshape(-1, wav.getnchannels())
            .mean(axis=1)
            / 32768
        )
        return np.interp(
            np.arange(0, len(samples), wav.getframerate() / 16000),
            np.arange(len(samples)),
            samples,
        ).astype("float32")


def benchmark(folder):
    os.environ["HF_HUB_OFFLINE"] = "1"
    from faster_whisper import WhisperModel

    cases = sorted(folder.glob("*.wav"))
    if not cases:
        raise ValueError("No WAV files in the given folder")
    profile = studio.read()
    paired = all(p.with_suffix(".wispr.txt").exists() for p in cases)
    for name in ["base", "small"] + (["wispr"] if paired else []):
        if name != "wispr":
            model = WhisperModel(
                name, device="cpu", compute_type="int8", local_files_only=True
            )
        total = missed = flagged = adjusted = 0
        elapsed = []
        for path in cases:
            expected = path.with_suffix(".txt").read_text(encoding="utf-8-sig").strip()
            if not words(expected):
                raise ValueError("Missing reference words for " + path.name)
            if name == "wispr":
                actual = path.with_suffix(".wispr.txt").read_text(encoding="utf-8-sig")
            else:
                sample = audio(path)
                start = time.monotonic()
                parts, _ = model.transcribe(
                    sample,
                    beam_size=2,
                    vad_filter=True,
                    condition_on_previous_text=False,
                )
                actual = studio.format_text(
                    " ".join(p.text.strip() for p in parts), profile, "Standard"
                )
                elapsed.append(time.monotonic() - start)
            diff = errors(words(expected), words(actual))
            adjusted += errors(
                *[
                    [studio.NUMBER_WORDS.get(w, w) for w in words(t)]
                    for t in (expected, actual)
                ]
            )
            total += len(words(expected))
            missed += diff
            flagged += bool(
                studio.changed_details(expected, actual, profile["dictionary"])
            )
            print(name, path.name, diff, "word edits")
        timing = (
            f"{sum(elapsed) / len(elapsed):.2f}s mean decode"
            if elapsed
            else "timing unavailable"
        )
        print(
            f"{name}: {missed}/{total} word edits ({100 * missed / total:.1f}% WER), {adjusted} edits after normalizing 0-10, {flagged}/{len(cases)} detail flags, {timing}"
        )
        if name != "wispr":
            del model
    if not paired:
        print("No full set of Wispr outputs. Skipped comparison.")


if __name__ == "__main__":
    benchmark(Path(sys.argv[1]))
