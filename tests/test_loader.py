import json

import pytest

from src.loader import LoaderError, load_laps
from src.models import ExclusionReason, coerce


def test_transpose_produces_per_lap_records(fixture_path):
    laps, exclusions = load_laps(fixture_path)
    assert len(laps) == 8
    assert exclusions == []
    first = laps[0]
    assert first.driver == "AAA"
    assert first.session == "Q1"
    assert first.lap_number == 1
    assert first.time == 90.0
    assert first.is_pit_out is True   # pout present
    assert first.is_pit_in is False   # pin "None"


def test_none_coercion_for_time_and_sectors(fixture_path):
    laps, _ = load_laps(fixture_path)
    ccc = next(l for l in laps if l.driver == "CCC")
    assert ccc.time is None
    assert ccc.s1 is None and ccc.s2 is None and ccc.s3 is None


def test_coerce_helper():
    assert coerce("None") is None
    assert coerce(None) is None
    assert coerce(81.802) == 81.802
    assert coerce("ALB") == "ALB"


def test_mismatched_array_lengths_fail_cleanly(tmp_path):
    bad = {"drv": ["AAA", "BBB"], "qs": ["Q1"]}  # differing lengths
    path = tmp_path / "bad.json"
    path.write_text(json.dumps(bad))
    with pytest.raises(LoaderError, match="differing lengths"):
        load_laps(str(path))


def test_missing_file():
    with pytest.raises(LoaderError, match="not found"):
        load_laps("does/not/exist.json")


def test_invalid_json(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{ not valid json ")
    with pytest.raises(LoaderError, match="Invalid JSON"):
        load_laps(str(path))


def test_empty_object_rejected(tmp_path):
    path = tmp_path / "empty.json"
    path.write_text("{}")
    with pytest.raises(LoaderError, match="non-empty"):
        load_laps(str(path))


def test_bom_is_handled(tmp_path, fixture_dict):
    path = tmp_path / "bom.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps(fixture_dict).encode("utf-8"))
    laps, _ = load_laps(str(path))
    assert len(laps) == 8


def test_unparseable_row_becomes_malformed_not_fatal(tmp_path):
    # lap number "abc" cannot become an int -> MALFORMED, but the other row survives.
    data = {
        "drv": ["AAA", "BBB"],
        "qs": ["Q1", "Q1"],
        "lap": ["abc", 1],
        "time": [90.0, 91.0],
        "del": [False, False],
        "pin": ["None", "None"],
        "pout": ["None", "None"],
        "s1": ["None", "None"],
        "s2": ["None", "None"],
        "s3": ["None", "None"],
        "pb": [False, False],
    }
    path = tmp_path / "partial.json"
    path.write_text(json.dumps(data))
    laps, exclusions = load_laps(str(path))
    assert len(laps) == 1 and laps[0].driver == "BBB"
    assert len(exclusions) == 1
    assert exclusions[0].reason is ExclusionReason.MALFORMED
    assert exclusions[0].driver == "AAA"
