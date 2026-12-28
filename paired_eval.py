"""Offline paired evaluation of short PCM recordings. No transcript uploads."""

import argparse
import hashlib
import json
import time
from pathlib import Path

from benchmark import audio, errors, words


def plan(folder):
    files = sorted(folder.glob("*.wav"))
    if not files:
        raise ValueError("Add WAV files and matching reference .txt files")
    cases = []
    for path in files:
        key = path.stem
        ref = path.with_suffix(".txt").read_text(encoding="utf-8-sig").strip()
        if not words(ref):
            raise ValueError("Empty reference for " + key)
        sample = audio(path)
        if not 0 < len(sample) <= 25 * 16000:
            raise ValueError("Use clips up to 25 seconds: " + key)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        cases.append((path, digest, ref))
    return cases


def read_outputs(folder, cases, provider):
    outputs = {}
    for path, digest, _ in cases:
        report = folder / (path.stem + "." + provider + ".json")
        if not report.exists():
            return None
        result = json.loads(report.read_text(encoding="utf-8-sig"))
        if result["sha256"] != digest or not isinstance(result["text"], str):
            raise ValueError("Wrong recording or invalid transcript: " + report.name)
        outputs[path.stem] = result["text"]
    return outputs


def summarize(cases, outputs):
    stats = {}
    for path, _, reference in cases:
        key = path.stem
        ref = words(reference)
        n = errors(ref, words(outputs[key]))
        for group in {key.partition("-")[0], "overall"}:
            row = stats.setdefault(group, dict(clips=0, words=0, edits=0))
            row["clips"] += 1
            row["words"] += len(ref)
            row["edits"] += n
    for row in stats.values():
        row["wer_percent"] = round(100 * row["edits"] / row["words"], 2)
    return stats


def run(folder, size, verbatim=False):
    cases = plan(folder)
    wispr = read_outputs(folder, cases, "wispr")
    import quiettype as q

    q.profile = dict(
        dictionary="", snippets="", pack="General", speech=size, fluent=not verbatim
    )
    q.load()
    if getattr(q, "loaded_size", None) != size:
        raise RuntimeError("Missing requested Whisper model")
    output = {}
    start = time.monotonic()
    for path, digest, ref in cases:
        group = path.stem.partition("-")[0]
        lang = {"hinglish": "hi-en", "banglish": "bn-en"}.get(group, "en")
        raw = q.decode(audio(path), lang, False)
        text = (
            raw
            if verbatim
            else q.studio.format_text(raw, q.profile, "Standard", lang == "en")
        )
        output[path.stem] = text
    result = {
        "quiettype": summarize(cases, output),
        "seconds": round(time.monotonic() - start, 2),
    }
    if wispr is None:
        result["wispr"] = "Missing paired transcripts. No head-to-head result."
    else:
        result["wispr"] = summarize(cases, wispr)
        delta = (
            result["quiettype"]["overall"]["edits"]
            - result["wispr"]["overall"]["edits"]
        )
        result["fewer_edits_on_this_set"] = (
            "tie" if not delta else ("quiettype" if delta < 0 else "wispr")
        )
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--size", choices=["base", "small"], default="small")
    parser.add_argument("--verbatim", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.size, args.verbatim), indent=2))
