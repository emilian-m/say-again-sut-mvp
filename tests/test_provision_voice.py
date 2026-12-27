import hashlib
import io
from unittest.mock import patch

import pytest

from sayagain_ws_sut import provision_voice as voices


@pytest.mark.parametrize(
    "locale, folder, name",
    [
        ("de-DE", "de/de_DE/kerstin/medium", "de_DE-kerstin-medium.onnx"),
        ("en-US", "en/en_US/kristin/medium", "en_US-kristin-medium.onnx"),
    ],
)
@pytest.mark.parametrize("corrupt", [None, "model", "config"])
def test_only_selected_verified_pair_is_installed(tmp_path, monkeypatch, locale, folder, name, corrupt):
    files = {name: b"model", name + ".json": b"config"}
    for filename, data in files.items():
        assert len(bytes.fromhex(voices.CHECKSUMS[filename])) == 32
        monkeypatch.setitem(voices.CHECKSUMS, filename, hashlib.sha256(data).hexdigest())

    requested = []

    def download(url, timeout):
        requested.append(url)
        data = files[url.split("/")[-1]]
        return io.BytesIO(b"bad" if data.decode() == corrupt else data)

    with patch.object(voices, "urlopen", download):
        if corrupt:
            with pytest.raises(ValueError, match="checksum mismatch"):
                voices.provision(locale, tmp_path)
            assert not list(tmp_path.iterdir())
        else:
            voices.provision(locale, tmp_path)
            assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == files
            assert requested == [f"{voices.BASE}/{folder}/{f}" for f in files]
