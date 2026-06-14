"""A small, hand-built column-oriented fixture mirroring the real file's quirks.

Drivers, by design:
  AAA  Q1->Q2->Q3, normal; in Q1 its fastest lap is DELETED so the best must fall
       through to the next valid lap.
  BBB  Q1 only; one valid lap. Exercises "did not participate" for Q2/Q3.
  CCC  Entered Q1 but every lap invalid (null time) -> "no valid lap set",
       and ranks last in the Q1 bucket.
  DDD  Entered Q3 (so bucketed top) but set no valid Q3 time -> ranks last in Q3.

Only the fields the loader reads are populated; "None" is the string sentinel.
"""

import json

import pytest

# (drv, qs, lap, time, del, pin, pout, s1, s2, s3, pb)
ROWS = [
    # AAA — Q1: lap1 valid 90.0; lap2 fastest 88.0 but DELETED -> best is 90.0
    ("AAA", "Q1", 1, 90.0, False, "None", 10.0, 30.0, 30.0, 30.0, False),
    ("AAA", "Q1", 2, 88.0, True, "None", "None", 29.0, 29.0, 30.0, False),
    ("AAA", "Q2", 3, 87.5, False, "None", "None", 29.0, 29.0, 29.5, True),
    ("AAA", "Q3", 4, 86.0, False, "None", "None", 28.0, 29.0, 29.0, True),
    # BBB — Q1 only
    ("BBB", "Q1", 1, 91.0, False, "None", 10.0, 30.0, 30.0, 31.0, True),
    # CCC — Q1 only, all null time (out-lap) -> no valid lap
    ("CCC", "Q1", 1, "None", False, "None", 12.0, "None", "None", "None", False),
    # DDD — entered Q3 but no valid Q3 time; has a valid Q2 time
    ("DDD", "Q2", 2, 87.0, False, "None", "None", 29.0, 29.0, 29.0, True),
    ("DDD", "Q3", 3, "None", False, "None", 15.0, "None", "None", "None", False),
]

COLUMNS = ["drv", "qs", "lap", "time", "del", "pin", "pout", "s1", "s2", "s3", "pb"]


@pytest.fixture
def fixture_dict():
    """The fixture as a column-oriented dict (parallel arrays)."""
    return {col: [row[i] for row in ROWS] for i, col in enumerate(COLUMNS)}


@pytest.fixture
def fixture_path(tmp_path, fixture_dict):
    path = tmp_path / "laps.json"
    path.write_text(json.dumps(fixture_dict))
    return str(path)
