"""Fetch optional training material. Run from an empty data folder."""

from pathlib import Path

import requests


def download(name, url, limit=None):
    dest = Path(name)
    if dest.exists():
        raise FileExistsError(dest)
    headers = {"Range": f"bytes=0-{limit - 1}"} if limit else {}
    with requests.get(url, headers=headers, stream=True, timeout=180) as response:
        response.raise_for_status()
        if limit and response.status_code != 206:
            raise ValueError("Server did not support byte ranges")
        with dest.open("xb") as out:
            for block in response.iter_content(1024 * 1024):
                out.write(block)


if __name__ == "__main__":
    hf = "https://huggingface.co/datasets/"
    for split in ("train", "test"):
        suffix = "_test" if split == "test" else ""
        download(
            "digits" + suffix + ".parquet",
            hf
            + "gradient-queen/spoken-digits-indian-english/resolve/084980e72b42f2e0f6410db320aaad003ae58844/data/"
            + split
            + "-00000-of-00001.parquet",
        )
        total = 23 if split == "train" else 2
        download(
            "mix" + suffix + ".parquet",
            hf
            + "dianavdavidson/MUCS-Hinglish/resolve/3c66ee127a7b0e0a746d4df1002858567135edc1/data/"
            + split
            + f"-00000-of-{total:05d}.parquet",
        )
        name, limit = (
            ("bn40.gz", 40000000) if split == "train" else ("bntest.gz", 28000000)
        )
        download(
            name,
            "https://openslr.trmal.net/resources/104/Bengali-English_"
            + split
            + ".tar.gz",
            limit,
        )
