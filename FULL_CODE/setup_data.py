"""Fetch the pinned public pack and CPU embedding files once before judging."""

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "R3_Grounded_Shopping_Assistant"
MODEL = ROOT / "models"
HF = "https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/"


def fetch(url, path, sha):
    if path.exists() and hashlib.sha256(path.read_bytes()).hexdigest() == sha:
        return
    print("Fetching", path.name)
    with urllib.request.urlopen(url, timeout=120) as response:
        content = response.read()
    if hashlib.sha256(content).hexdigest() != sha:
        raise ValueError(f"Unexpected checksum for {path.name}. Check the release before using it.")
    path.write_bytes(content)


if __name__ == "__main__":
    archive = ROOT / "R3.zip"
    fetch(
        "https://www.zenith2k26.tech/packs/R3_Grounded_Shopping_Assistant.zip",
        archive,
        "282caf00cb7e1ab747db5037f0b74788a9ad00f5fa76d25f28baa82355cf039b",
    )
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not (ROOT / name).exists():
                z.extract(name, ROOT)
    if "--rules-only" not in sys.argv:
        MODEL.mkdir(exist_ok=True)
        fetch(
            HF + "tokenizer.json",
            MODEL / "tokenizer.json",
            "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
        )
        fetch(
            HF + "onnx/model_quint8_avx2.onnx",
            MODEL / "model_quint8_avx2.onnx",
            "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
        )
    print("Ready for offline use.")
