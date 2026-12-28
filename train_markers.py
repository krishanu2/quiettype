"""Fit a restricted discourse-marker scorer to aligned, acted conversation transcripts."""

import json
import re
import sys
from difflib import SequenceMatcher
from pathlib import Path

import pyarrow.parquet as pq
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

import studio
from benchmark import errors, words
from conversation import CUE, cue_features, markers, smooth


def rows(path):
    data = pq.read_table(path, columns=["transcript_a", "transcript_c"])
    return zip(data.column(0).to_pylist(), data.column(1).to_pylist())


def run(root):
    features, targets = [], []
    train = list(rows(root / "dis_train.parquet"))
    for source, target in train:
        tokens = list(re.finditer(r"\w+", source))
        matches = SequenceMatcher(
            None,
            [m[0].lower() for m in tokens],
            re.findall(r"\w+", target.lower()),
            autojunk=False,
        )
        kept = {
            pos for i, _, n in matches.get_matching_blocks() for pos in range(i, i + n)
        }
        for cue in CUE.finditer(source):
            features.append(cue_features(source, cue))
            targets.append(
                int(
                    not any(
                        i in kept
                        for i, t in enumerate(tokens)
                        if cue.start() <= t.start() < cue.end()
                    )
                )
            )
    v = DictVectorizer()
    model = LogisticRegression(max_iter=400).fit(v.fit_transform(features), targets)
    weights = dict(zip(v.feature_names_, map(float, model.coef_[0])))
    weights["bias"] = float(model.intercept_[0])
    Path("markers.json").write_text(json.dumps(weights, indent=2))
    edits = [0, 0]
    total = 0
    test = list(rows(root / "dis.parquet"))
    for source, target in test:
        ref = words(target)
        initial = studio.clean_text(source)
        total += len(ref)
        for i, text in enumerate([initial, smooth(markers(initial, weights))]):
            edits[i] += errors(ref, words(text))
    result = dict(
        pairs=len(train), cues=len(features), test=len(test), words=total, edits=edits
    )
    print(result)
    Path("marker_metrics.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
