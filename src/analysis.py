"""Pure analysis stage: partition valid laps, find bests, derive the grid.

No I/O here. Everything takes ``Lap``/``Exclusion`` values and returns plain data,
which keeps the logic trivially unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from .models import Exclusion, ExclusionReason, Lap

# Session depth ordering: a driver is bucketed by the *deepest* session they entered.
SESSION_ORDER = {"Q1": 1, "Q2": 2, "Q3": 3}
SESSIONS = ("Q1", "Q2", "Q3")


def partition_valid(laps: list[Lap]) -> tuple[list[Lap], list[Exclusion]]:
    """Split laps into valid flying laps and exclusions.

    A valid lap has a time *and* is not deleted. Null-time laps (in/out/prep) and
    steward-deleted laps each yield an Exclusion with the appropriate reason. The
    null-time check comes first so a deleted-and-null lap is reported as NULL_TIME.
    """
    valid: list[Lap] = []
    exclusions: list[Exclusion] = []
    for lap in laps:
        if lap.time is None:
            reason = ExclusionReason.NULL_TIME
        elif lap.deleted:
            reason = ExclusionReason.DELETED
        else:
            valid.append(lap)
            continue
        exclusions.append(
            Exclusion(lap.driver, lap.session, lap.lap_number, lap.time, reason)
        )
    return valid, exclusions


class SessionState(str, Enum):
    BEST_LAP = "BEST_LAP"                 # set a valid flying lap
    NO_VALID_LAP = "NO_VALID_LAP"         # entered, but every lap invalid
    DID_NOT_PARTICIPATE = "DID_NOT_PARTICIPATE"  # no laps at all in this session


@dataclass(frozen=True)
class SessionBest:
    """Best valid lap for one driver in one session, plus any faster laps that were
    excluded (so the CLI can explain *why* the headline time isn't faster)."""

    session: str
    state: SessionState
    best_lap: Optional[Lap]
    faster_excluded: list[Exclusion]


def best_per_session(
    driver: str, valid: list[Lap], exclusions: list[Exclusion]
) -> dict[str, SessionBest]:
    """For each of Q1/Q2/Q3, the driver's best valid lap and its three-state status."""
    # Did the driver appear in the session at all? Drawn from valid laps + exclusions,
    # since a driver with only invalid laps still "participated".
    seen: dict[str, bool] = {s: False for s in SESSIONS}
    for lap in valid:
        if lap.driver == driver:
            seen[lap.session] = True
    for exc in exclusions:
        if exc.driver == driver and exc.session in seen:
            seen[exc.session] = True

    result: dict[str, SessionBest] = {}
    for session in SESSIONS:
        laps = [l for l in valid if l.driver == driver and l.session == session]
        if laps:
            best = min(laps, key=lambda l: l.time)  # time guaranteed non-None in valid
            faster = [
                e
                for e in exclusions
                if e.driver == driver
                and e.session == session
                and e.time is not None
                and e.time < best.time
            ]
            result[session] = SessionBest(
                session, SessionState.BEST_LAP, best, sorted(faster, key=lambda e: e.time)
            )
        elif seen[session]:
            result[session] = SessionBest(session, SessionState.NO_VALID_LAP, None, [])
        else:
            result[session] = SessionBest(
                session, SessionState.DID_NOT_PARTICIPATE, None, []
            )
    return result


def _deepest_session_entered(all_laps: list[Lap]) -> dict[str, str]:
    """Work out the furthest session each driver reached (Q3 beats Q2 beats Q1)."""
    deepest: dict[str, str] = {}
    for lap in all_laps:
        current = deepest.get(lap.driver)
        if current is None or SESSION_ORDER[lap.session] > SESSION_ORDER[current]:
            deepest[lap.driver] = lap.session
    return deepest


def _best_valid_time(driver: str, session: str, valid: list[Lap]) -> Optional[float]:
    """Fastest valid lap time a driver set in a session, or None if they set none."""
    times = [l.time for l in valid if l.driver == driver and l.session == session]
    return min(times) if times else None


def derive_grid(valid: list[Lap], all_laps: list[Lap]) -> list[tuple[int, str]]:
    """Derive the classified grid because the ``pos`` field is entirely empty.

    1. Bucket each driver by the deepest session they *entered* (Q3 > Q2 > Q1).
    2. Within a bucket, rank by best valid time in that session, ascending.
    3. A driver who entered but set no valid time there ranks last in the bucket.

    Q3 fills the top, then Q2-only, then Q1-only, yielding a complete 1..N grid.
    The real Australian GP data is 9 in Q3, 7 in Q2, 4 in Q1 (not a clean 10/5/5),
    which is exactly why the rule keys off "deepest session entered", not headcounts.
    """
    deepest = _deepest_session_entered(all_laps)

    grid: list[str] = []
    for session in ("Q3", "Q2", "Q1"):
        drivers = [d for d, s in deepest.items() if s == session]
        # Sort key: drivers with a valid time first (by time asc); no-valid-time last.
        # Ties broken by driver code for determinism.
        drivers.sort(
            key=lambda d: (
                _best_valid_time(d, session, valid) is None,
                _best_valid_time(d, session, valid)
                if _best_valid_time(d, session, valid) is not None
                else 0.0,
                d,
            )
        )
        grid.extend(drivers)

    return [(position, driver) for position, driver in enumerate(grid, start=1)]


def classified_position(driver: str, grid: list[tuple[int, str]]) -> Optional[int]:
    """Position for a driver from a derived grid, or None if absent."""
    for position, name in grid:
        if name == driver:
            return position
    return None
