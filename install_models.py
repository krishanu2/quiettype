"""Online provisioning only. The desktop application never imports this module."""

import hashlib
from urllib.request import urlopen

from faster_whisper.utils import download_model

from studio import HOME, WRITERS

SHA = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
URL = (
    "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/"
    "9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf"
)


def install(name):
    path = HOME / WRITERS[name][0]
    quality = name == "Qwen 1.5B"
    url, sha = URL, SHA
    if quality:
        url = (
            "https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/"
            "91cad51170dc346986eccefdc2dd33a9da36ead9/qwen2.5-1.5b-instruct-q4_k_m.gguf"
        )
        sha = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
    if name == "Llama 3.2 1B":
        url = "https://huggingface.co/bartowski/Llama-3.2-1B-Instruct-GGUF/resolve/067b946cf014b7c697f3654f621d577a3e3afd1c/Llama-3.2-1B-Instruct-Q4_K_M.gguf"
        sha = "6f85a640a97cf2bf5b8e764087b1e83da0fdb51d7c9fab7d0fece9385611df83"

    def verified(file):
        with file.open("rb") as f:
            return hashlib.file_digest(f, "sha256").hexdigest() == sha

    if path.exists() and verified(path):
        return
    tmp = path.with_suffix(".download")
    with urlopen(url, timeout=240) as source, tmp.open("wb") as out:
        while block := source.read(1024 * 1024):
            out.write(block)
    if not verified(tmp):
        raise ValueError("Model verification failed. Retry Setup.cmd.")
    tmp.replace(path)


if __name__ == "__main__":
    HOME.mkdir(exist_ok=True, parents=True)
    for size in ("base", "small", "base.en"):
        print("Checking Whisper", size)
        try:
            download_model(size, local_files_only=True)
        except Exception:
            download_model(size)
    for name in WRITERS:
        print("Checking", name)
        install(name)
