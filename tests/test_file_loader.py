import hashlib

import pytest
from viper.artifact_values import FileObject
from viper.references import FileIdentity

from bami.loaders.file import load


def test_file_loader(tmp_path):
    path = tmp_path / "payload"
    raw = b"fixture"
    path.write_bytes(raw)
    file = FileObject(
        identity=FileIdentity(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw)),
        _opener=lambda: path.open("rb"),
    )

    assert load(file) is file
    assert file.read_bytes() == raw
    path.unlink()
    with pytest.raises(FileNotFoundError):
        load(file)
