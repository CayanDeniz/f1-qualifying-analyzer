from src.analysis import (
    SessionState,
    best_per_session,
    classified_position,
    derive_grid,
    partition_valid,
)
from src.loader import load_laps
from src.models import ExclusionReason


def _analyse(fixture_path):
    laps, load_exc = load_laps(fixture_path)
    valid, lap_exc = partition_valid(laps)
    return laps, valid, lap_exc + load_exc


def test_partition_classifies_exclusion_reasons(fixture_path):
    _, valid, exclusions = _analyse(fixture_path)
    reasons = {e.reason for e in exclusions}
    assert ExclusionReason.DELETED in reasons    # AAA Q1 lap2
    assert ExclusionReason.NULL_TIME in reasons  # CCC, DDD out-laps
    # 8 laps, 2 null-time + 1 deleted excluded -> 5 valid
    assert len(valid) == 5


def test_best_excludes_faster_deleted_lap(fixture_path):
    _, valid, exclusions = _analyse(fixture_path)
    bests = best_per_session("AAA", valid, exclusions)
    q1 = bests["Q1"]
    assert q1.state is SessionState.BEST_LAP
    assert q1.best_lap.time == 90.0          # not the deleted 88.0
    assert len(q1.faster_excluded) == 1      # the 88.0 deleted lap is surfaced
    assert q1.faster_excluded[0].time == 88.0
    assert q1.faster_excluded[0].reason is ExclusionReason.DELETED


def test_q1_only_driver_did_not_participate_later(fixture_path):
    _, valid, exclusions = _analyse(fixture_path)
    bests = best_per_session("BBB", valid, exclusions)
    assert bests["Q1"].state is SessionState.BEST_LAP
    assert bests["Q2"].state is SessionState.DID_NOT_PARTICIPATE
    assert bests["Q3"].state is SessionState.DID_NOT_PARTICIPATE


def test_all_invalid_laps_means_no_valid_lap_set(fixture_path):
    _, valid, exclusions = _analyse(fixture_path)
    bests = best_per_session("CCC", valid, exclusions)
    assert bests["Q1"].state is SessionState.NO_VALID_LAP


def test_grid_uses_deepest_session_and_places_no_time_last(fixture_path):
    laps, valid, _ = _analyse(fixture_path)
    grid = derive_grid(valid, laps)
    order = [driver for _, driver in grid]
    # AAA (Q3, valid) -> pole. DDD entered Q3 but no valid Q3 time -> last in Q3 bucket.
    # Then Q2-only: none. Then Q1-only: BBB (valid) ahead of CCC (no valid time).
    assert order == ["AAA", "DDD", "BBB", "CCC"]
    assert grid[0] == (1, "AAA")
    assert classified_position("CCC", grid) == 4
    assert classified_position("ZZZ", grid) is None


def test_grid_reproduces_real_oracle():
    """Regression oracle: the grid from the bundled real file, from pole."""
    laps, load_exc = load_laps("data/session_laptimes.json")
    valid, _ = partition_valid(laps)
    grid = derive_grid(valid, laps)
    order = [driver for _, driver in grid]
    oracle = (
        "RUS ANT HAD LEC PIA NOR HAM LAW LIN BOR "
        "HUL BEA OCO GAS ALB COL ALO PER BOT VER"
    ).split()
    assert order == oracle
