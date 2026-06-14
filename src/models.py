"""Domain types for the qualifying analyser.

The source file is column-oriented and uses the *string* ``"None"`` in place of a
real JSON ``null``. ``coerce`` normalises that sentinel to ``None`` so the rest of
the pipeline can reason about genuine absence with plain Python types.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional


def coerce(value: Any) -> Any:
    """Map the dataset's ``"None"`` sentinel (and real null) to ``None``.

    Everything else is returned untouched. Lap times and sectors in this dataset
    are already floats in seconds, so no time-string parsing is required.
    """
    if value is None or value == "None":
        return None
    return value


class ExclusionReason(str, Enum):
    """Why a lap was dropped from the pool of valid flying laps."""

    NULL_TIME = "NULL_TIME"  # no recorded lap time (in/out/prep laps)
    DELETED = "DELETED"      # deleted by stewards, e.g. track-limits violation
    MALFORMED = "MALFORMED"  # a row that could not be parsed into a Lap


@dataclass(frozen=True)
class Lap:
    """A single timed (or attempted) lap for one driver in one session."""

    driver: str
    session: str               # "Q1" / "Q2" / "Q3"
    lap_number: Optional[int]
    time: Optional[float]      # seconds, or None
    deleted: bool
    is_pit_in: bool            # pin present -> this is an in-lap
    is_pit_out: bool           # pout present -> this is an out-lap
    s1: Optional[float]
    s2: Optional[float]
    s3: Optional[float]
    personal_best: bool


@dataclass(frozen=True)
class Exclusion:
    """An audit record for one dropped lap, read two ways: as a per-session note
    ('a faster lap was deleted') and as the load-summary tally."""

    driver: Optional[str]
    session: Optional[str]
    lap_number: Optional[int]
    time: Optional[float]
    reason: ExclusionReason
