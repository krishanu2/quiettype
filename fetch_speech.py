"""Download a bounded, reproducible subset of the public FLEURS recordings."""

import sys
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

BASE = "https://huggingface.co/datasets/google/fleurs/resolve/70bb2e84b976b7e960aa89f1c648e09c59f894dd/data/"
LANGS = "hi_in bn_in en_us ta_in te_in mr_in gu_in".split()


def fetch(task):
    lang, split, limit, folder = task
    root = folder / lang / split
    root.mkdir(parents=True, exist_ok=True)
    url = BASE + lang + "/"
    res = requests.get(url + split + ".tsv", timeout=45)
    res.raise_for_status()
    rows = [s.split("\t") for s in res.content.decode("utf8").splitlines()]
    refs = {r[1]: r[2] for r in rows if len(r) >= 3}
    count = 0
    with requests.get(
        url + "audio/" + split + ".tar.gz",
        headers={"Range": f"bytes=0-{limit * 950000 - 1}"},
        stream=True,
        timeout=120,
    ) as src:
        src.raise_for_status()
        with tarfile.open(fileobj=src.raw, mode="r|gz") as tar:
            for item in tar:
                name = Path(item.name).name
                if name in refs and name.endswith(".wav") and item.isfile():
                    (root / name).write_bytes(tar.extractfile(item).read())
                    (root / name).with_suffix(".txt").write_text(
                        refs[name], encoding="utf8"
                    )
                    count += 1
                    if count >= limit:
                        break
    print(lang, split, count, flush=True)
    if count != limit:
        raise ValueError("Incomplete subset")


if __name__ == "__main__":
    with ThreadPoolExecutor(3) as pool:
        list(
            pool.map(
                fetch,
                [
                    (lang, s, n, Path(sys.argv[1]))
                    for lang in LANGS
                    for s, n in [("test", 12), ("train", 48)]
                ],
            )
        )
