"""Serialization utilities for CSV files."""

from __future__ import annotations

import csv
import tempfile
from pathlib import Path
from typing import Any


def write_csv(
    filepath: Path,
    records: list[dict],
    keys: list[str],
    **kwargs: Any,
) -> int:
    """Write a CSV file."""
    with open(filepath, "w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=keys, dialect="excel", **kwargs)
        writer.writeheader()
        for record_count, record in enumerate(records, start=1):  # noqa: B007
            writer.writerow(record)

    return record_count


def write_header(
    filepath: Path, keys: list[str], encoding: str = "utf-8", **kwargs: Any
) -> None:
    """Write a header to a CSV file.

    Creates the parent directory if it doesn't exist.

    Args:
        filepath: Path to the CSV file
        keys: List of column names
        encoding: Character encoding to use (default: utf-8)
        **kwargs: Additional arguments to pass to csv.DictWriter
    """
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open("w", encoding=encoding, newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=keys, **kwargs)
        writer.writeheader()


def extend_header(
    filepath: Path,
    keys: list[str],
    encoding: str = "utf-8",
    **kwargs: Any,
) -> None:
    """Add columns to existing CSV rows and replace the file after writing."""
    with tempfile.TemporaryDirectory(dir=filepath.parent) as directory:
        temporary = Path(directory) / filepath.name
        with (
            filepath.open(encoding=encoding, newline="") as source,
            temporary.open("w", encoding=encoding, newline="") as destination,
        ):
            reader = csv.DictReader(source, **kwargs)
            writer = csv.DictWriter(destination, fieldnames=keys, **kwargs)
            writer.writeheader()
            # The writer accepts fields larger than the CSV reader's default.
            # Bound the limit by the generated file size and a portable C long.
            original_limit = csv.field_size_limit()
            file_limit = min(filepath.stat().st_size, 2**31 - 1)
            if file_limit > original_limit:
                csv.field_size_limit(file_limit)
            try:
                writer.writerows(reader)
            finally:
                if file_limit > original_limit:
                    csv.field_size_limit(original_limit)
        temporary.replace(filepath)


def write_batch(
    filepath: Path,
    records: list[dict],
    keys: list[str],
    encoding: str = "utf-8",
    **kwargs: Any,
) -> None:
    """Write a batch of records to a CSV file.

    Args:
        filepath: Path to the CSV file
        records: List of record dictionaries to write
        keys: List of column names
        encoding: Character encoding to use (default: utf-8)
        **kwargs: Additional arguments to pass to csv.DictWriter
    """
    with tempfile.NamedTemporaryFile("w+", encoding=encoding, newline="") as tmp_fp:
        writer = csv.DictWriter(tmp_fp, fieldnames=keys, **kwargs)
        writer.writerows(records)

        tmp_fp.seek(0)

        with filepath.open("a", encoding=encoding) as f:
            f.write(tmp_fp.read())


def read_csv(filepath: Path) -> list[dict]:
    """Read a CSV file."""
    result: list[dict] = []
    with open(filepath, newline="") as fp:
        reader = csv.DictReader(fp, delimiter=",", dialect="excel")
        result.extend(iter(reader))
    return result
