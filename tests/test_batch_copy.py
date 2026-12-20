"""Tests for copying staged CSV batches."""

from __future__ import annotations

import csv
import tempfile
from typing import TYPE_CHECKING, Any

from meltanolabs_target_csv.serialization import write_batch, write_header

if TYPE_CHECKING:
    from pathlib import Path

    import pytest


def test_write_batch_copies_staged_output_in_chunks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "output.csv"
    records = [{"notes": "α" * 80_000}, {"notes": 'quoted "value"'}]
    original = tempfile.NamedTemporaryFile
    reads: list[int] = []

    def track_reads(*args: Any, **kwargs: Any) -> Any:
        staged_file = original(*args, **kwargs)
        read = staged_file.read

        def bounded_read(size: int = -1) -> str:
            reads.append(size)
            return read(size)

        monkeypatch.setattr(staged_file, "read", bounded_read)
        return staged_file

    monkeypatch.setattr(tempfile, "NamedTemporaryFile", track_reads)
    write_header(path, ["notes"])
    write_batch(path, records, ["notes"])

    assert len(reads) > 1
    assert all(size > 0 for size in reads)
    with path.open(encoding="utf-8", newline="") as source:
        assert list(csv.DictReader(source)) == records
