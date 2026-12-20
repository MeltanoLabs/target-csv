"""Tests for timestamped CSV filenames."""

import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo

from meltanolabs_target_csv.sinks import CSVSink
from meltanolabs_target_csv.target import TargetCSV


def test_recreated_stream_sink_keeps_the_run_filename(tmp_path):
    target = TargetCSV(
        config={
            "output_path": str(tmp_path),
            "file_naming_scheme": "{stream_name}-{datestamp}-{timestamp}.csv",
            "timestamp_timezone": "Pacific/Auckland",
        },
    )
    schema = {"type": "object", "properties": {"id": {"type": "integer"}}}
    first = CSVSink(target, "contacts", schema.copy(), ["id"])
    replacement = CSVSink(target, "contacts", schema.copy(), ["id"])
    zone = ZoneInfo(target.config["timestamp_timezone"])
    start = datetime.datetime.fromtimestamp(target.initialized_at / 1000, tz=zone)
    with patch("meltanolabs_target_csv.sinks.datetime", wraps=datetime) as clock:
        clock.datetime.now.side_effect = [start, start + datetime.timedelta(days=1)]
        original_path = first.output_file
        replacement_path = replacement.output_file

    datestamp = start.strftime(target.config["datestamp_format"])
    timestamp = start.strftime(target.config["timestamp_format"])
    assert (
        original_path
        == replacement_path
        == tmp_path / f"contacts-{datestamp}-{timestamp}.csv"
    )
