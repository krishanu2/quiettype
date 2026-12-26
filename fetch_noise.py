import struct
import zlib
from pathlib import Path

import requests


def fetch(place):
    url = f"https://zenodo.org/records/1227121/files/{place}_16k.zip?download=1"
    with requests.get(
        url, headers={"Range": "bytes=0-11999999"}, stream=True, timeout=90
    ) as r:
        r.raise_for_status()
        blob = r.raw.read(12000000)
    while blob[:4] == b"PK\x03\x04":
        method, crc, size, raw, n, e = struct.unpack_from("<H4xIIIHH", blob, 8)
        name = blob[30 : 30 + n]
        blob = blob[30 + n + e :]
        print(place, name, size, flush=True)
        if name.lower().endswith(b".wav"):
            data = zlib.decompress(blob[:size], -15) if method == 8 else blob[:size]
            assert len(data) == raw and zlib.crc32(data) == crc
            Path(place + ".wav").write_bytes(data)
            return
        blob = blob[size:]
    raise ValueError(blob[:20])


if __name__ == "__main__":
    for place in ["OOFFICE", "STRAFFIC", "DKITCHEN", "TBUS"]:
        fetch(place)
