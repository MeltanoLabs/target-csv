"""Tests standard target features using the built-in SDK tests library."""

from __future__ import annotations

import csv
import json
import sys
from importlib.resources import files
from io import StringIO
from typing import TYPE_CHECKING, Any

import pytest
from singer_sdk.testing import get_target_test_class
from singer_sdk.testing.suites import SingerTestSuite
from singer_sdk.testing.templates import TargetFileTestTemplate

from meltanolabs_target_csv.serialization import read_csv
from meltanolabs_target_csv.target import TargetCSV

from . import data_files

if sys.version_info >= (3, 12):
    from typing import override
else:
    from typing_extensions import override

if TYPE_CHECKING:
    from importlib.abc import Traversable

SAMPLE_CONFIG: dict[str, Any] = {
    "escape_character": "\\",
}


class MultipleStreamsTest(TargetFileTestTemplate):
    name = "users_and_employees"

    @override
    @property
    def singer_filepath(self) -> Traversable:
        return files(data_files) / f"{self.name}.singer"


TestTargetCSV = get_target_test_class(
    TargetCSV,
    config=SAMPLE_CONFIG,
    custom_suites=[
        SingerTestSuite(
            kind="target",
            tests=[MultipleStreamsTest],
        )
    ],
)


@pytest.mark.parametrize("batch_size", [1, 100])
@pytest.mark.parametrize("old_value", ["old", ("quoted, text\n" * 11_000)])
def test_schema_change_preserves_rows_and_aligns_columns(
    tmp_path, batch_size, old_value
) -> None:
    """Write one CSV when a stream changes its columns mid-sync."""
    target = TargetCSV(
        config={"output_path": str(tmp_path), "batch_size_rows": batch_size}
    )
    messages = [
        {
            "type": "SCHEMA",
            "stream": "accounts",
            "schema": {
                "type": "object",
                "properties": {
                    "id": {"type": "integer"},
                    "old": {"type": "string"},
                },
            },
            "key_properties": ["id"],
        },
        {"type": "RECORD", "stream": "accounts", "record": {"id": 1, "old": old_value}},
        {
            "type": "SCHEMA",
            "stream": "accounts",
            "schema": {
                "type": "object",
                "properties": {
                    "new": {"type": "string"},
                    "id": {"type": "integer"},
                },
            },
            "key_properties": ["id"],
        },
        {"type": "RECORD", "stream": "accounts", "record": {"id": 2, "new": "new"}},
    ]

    limit = csv.field_size_limit()
    target.listen(StringIO("\n".join(map(json.dumps, messages))))
    assert csv.field_size_limit() == limit

    csv.field_size_limit(max(limit, len(old_value)))
    try:
        rows = read_csv(tmp_path / "accounts.csv")
    finally:
        csv.field_size_limit(limit)

    assert rows == [
        {"id": "1", "old": old_value, "new": ""},
        {"id": "2", "old": "", "new": "new"},
    ]


def test_streams_sharing_output_path_do_not_overwrite(tmp_path) -> None:
    """Reject a second stream that would overwrite an already written file."""
    target = TargetCSV(
        config={
            "output_path": str(tmp_path),
            "file_naming_scheme": "shared.csv",
            "batch_size_rows": 1,
        }
    )
    schema = {"type": "object", "properties": {"id": {"type": "integer"}}}
    messages = [
        {
            "type": "SCHEMA",
            "stream": "accounts",
            "schema": schema,
            "key_properties": [],
        },
        {"type": "RECORD", "stream": "accounts", "record": {"id": 1}},
        {
            "type": "SCHEMA",
            "stream": "contacts",
            "schema": schema,
            "key_properties": [],
        },
    ]

    with pytest.raises(ValueError, match="accounts.*contacts"):
        target.listen(StringIO("\n".join(map(json.dumps, messages))))

    assert read_csv(tmp_path / "shared.csv") == [{"id": "1"}]


@pytest.mark.parametrize("overwrite_behavior", ["append_records", "replace_file"])
def test_existing_csv_honors_overwrite_behavior(tmp_path, overwrite_behavior) -> None:
    """Keep earlier rows only when append mode is selected."""
    output_file = tmp_path / "accounts.csv"
    output_file.write_text('name,id\n"first",1', encoding="utf-8")
    target = TargetCSV(
        config={"output_path": str(tmp_path), "overwrite_behavior": overwrite_behavior}
    )
    messages = [
        {
            "type": "SCHEMA",
            "stream": "accounts",
            "schema": {
                "type": "object",
                "properties": {"id": {"type": "integer"}, "status": {"type": "string"}},
            },
            "key_properties": ["id"],
        },
        {
            "type": "RECORD",
            "stream": "accounts",
            "record": {"id": 2, "status": "active"},
        },
    ]

    target.listen(StringIO("\n".join(map(json.dumps, messages))))

    if overwrite_behavior == "append_records":
        assert (
            output_file.read_text(encoding="utf-8").splitlines()[0] == "name,id,status"
        )
        assert read_csv(output_file) == [
            {"name": "first", "id": "1", "status": ""},
            {"name": "", "id": "2", "status": "active"},
        ]
    else:
        assert read_csv(output_file) == [{"id": "2", "status": "active"}]
