"""Provision the six regional CTC models outside the app."""

import hashlib
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(os.environ["LOCALAPPDATA"]) / "QuietType"
URL = "https://huggingface.co/sulabhkatiyar/indicconformer-120m-onnx/resolve/16f1697d0631c9bb88e371fca24577efe0aa8617"
HASHES = {
    "hi": "fb362cae38fd183546d92a614bab2dcb6098702d53efb8e2f6fe850cda43e0d1",
    "bn": "2f19f179844ac6cfb0d7e940696fc1dc6535fc725d2aacd4d43c6d1f3e9016f8",
    "gu": "26d581cb44632cbbf11692cad6929972cbc03fc738167716521b61efc571f793",
    "mr": "f39ebf19d0499aa0a124d4861a05e5c5b0c13a2271114f12302ac56ea161c5ac",
    "ta": "5770cfa60b7c528cb51c1c863e07ee2e3f47d66005ffb587399caea3f6338cad",
    "te": "5111ab6228bc42abbf62d92c37574bbf5f3c3a39f15426131792e4f61f7171e5",
}


def install(code):
    def verify(p, expected):
        with p.open("rb") as src:
            return hashlib.file_digest(src, "sha256").hexdigest() == expected

    for remote, ext, sha in [
        (
            "vocab.json",
            ".json",
            "69fb197067f139f7961e70fed986274f366c7d1c26f777aada635f6237b75d43",
        ),
        ("model.onnx", ".onnx", HASHES[code]),
    ]:
        dest = ROOT / (code + ext)
        if dest.exists() and verify(dest, sha):
            continue
        tmp = dest.with_suffix(".part")
        with (
            urlopen(f"{URL}/{code}/{remote}", timeout=240) as src,
            tmp.open("wb") as out,
        ):
            while block := src.read(1024 * 1024):
                out.write(block)
        if not verify(tmp, sha):
            raise ValueError(f"Check failed for {code} {remote}")
        tmp.replace(dest)
    print("Verified", code, flush=True)


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(install, HASHES))
