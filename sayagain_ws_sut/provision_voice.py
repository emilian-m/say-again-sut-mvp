"""Install one revision-pinned Piper model and its matching configuration."""

import argparse
import hashlib
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.error import HTTPError
from urllib.request import urlopen

from sayagain_ws_sut.locales import LOCALES

REVISION = "6992629d6fdfcf57cbf19cae34e747a532a390f6"
BASE = f"https://huggingface.co/rhasspy/piper-voices/resolve/{REVISION}"
# ONNX hashes match pinned Git LFS pointers. JSON hashes were computed from
# raw files verified against the pinned tree's Git blob IDs (see README).
CHECKSUMS = {
    "en_US-kristin-medium.onnx":
        "5849957f929cbf720c258f8458692d6103fff2f0e3d3b19c8259474bb06a18d4",
    "en_US-kristin-medium.onnx.json":
        "5681426d4aead22195de70531eeeeddb46493cfaffc5764b2ea3db73428b651c",
    "de_DE-kerstin-medium.onnx":
        "c56d70475fb99248a20e60dafbcd107475e60d7e01deec18ba65201d288d015d",
    "de_DE-kerstin-medium.onnx.json":
        "cf620f4fa16400f7e49d16b08fda3979d50f12d245870c0657e3b2e7ebf05081",
}


def provision(locale: str, directory: Path) -> None:
    profile = LOCALES[locale]
    model = profile.default_voice
    code, speaker, quality = Path(model).stem.split("-")
    url = f"{BASE}/{profile.language}/{code}/{speaker}/{quality}"
    directory.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=directory) as tmp:
        for name in (model, model + ".json"):
            path = Path(tmp) / name
            expected = CHECKSUMS[name]
            try:
                with urlopen(f"{url}/{name}", timeout=120) as response, path.open("wb") as out:
                    shutil.copyfileobj(response, out)
            except HTTPError as exc:
                detail = exc.read(1024).decode(errors="replace")
                raise RuntimeError(f"{name}: HTTP {exc.code} {detail}") from exc
            with path.open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                    raise ValueError(f"SHA-256 checksum mismatch for {name}")
        for path in Path(tmp).iterdir():
            path.replace(directory / path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("locale", choices=LOCALES)
    parser.add_argument("--directory", type=Path, default=Path.cwd())
    args = parser.parse_args()
    provision(args.locale, args.directory)
