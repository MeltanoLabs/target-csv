"""Tests for rewriting existing CSV headers."""

import os
import stat
from pathlib import Path

import pytest

from meltanolabs_target_csv.serialization import extend_header, read_csv


@pytest.mark.skipif(os.name != "posix", reason="POSIX file modes")
def test_extend_header_preserves_file_mode(tmp_path: Path) -> None:
    path = tmp_path / "contacts.csv"
    path.write_text("id\n1\n", encoding="utf-8")
    path.chmod(0o600)

    extend_header(path, ["id", "email"])

    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    assert read_csv(path) == [{"id": "1", "email": ""}]
