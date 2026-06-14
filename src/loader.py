"""Load and transpose the column-oriented lap-times JSON into ``Lap`` records.

The file is a single JSON object of parallel arrays (one array per field, all the
same length), *not* an array of lap objects. We validate that shape, then transpose
column ``i`` of every array into one ``Lap``. A row that cannot be built is recorded
as a MALFORMED exclusion and skipped rather than aborting the whole load.
"""

from __future__ import annotations

import json
from typing import Any, Optional

from .models import Exclusion, ExclusionReason, Lap, coerce


class LoaderError(Exception):
    """Raised when the file is missing, unreadable, or structurally unusable."""


def _to_float(value: Any) -> Optional[float]:
    """Coerce a cell to a float, keeping a missing value as None."""
    value = coerce(value)
    if value is None:
        return None
    return float(value)


def _to_int(value: Any) -> Optional[int]:
    """Coerce a cell to an int, keeping a missing value as None."""
    value = coerce(value)
    if value is None:
        return None
    return int(value)


def load_laps(path: str) -> tuple[list[Lap], list[Exclusion]]:
    """Return ``(laps, load_exclusions)``.

    Raises ``LoaderError`` for whole-file problems (missing file, invalid JSON,
    not an object, empty, mismatched array lengths). Individual unparseable rows
    do not raise; they become MALFORMED exclusions.
    """
    try:
        with open(path, "r", encoding="utf-8-sig") as handle:  # utf-8-sig strips BOM
            raw = json.load(handle)
    except FileNotFoundError as exc:
        raise LoaderError(f"Data file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise LoaderError(f"Invalid JSON in {path}: {exc}") from exc

    if not isinstance(raw, dict) or not raw:
        raise LoaderError("Expected a non-empty JSON object of parallel arrays.")

    if not all(isinstance(column, list) for column in raw.values()):
        raise LoaderError("Every field in the JSON object must be an array.")

    lengths = {len(column) for column in raw.values()}
    if len(lengths) != 1:
        raise LoaderError(
            f"Columns have differing lengths {sorted(lengths)}; "
            "the file is not a clean column-oriented table."
        )

    (row_count,) = lengths
    laps: list[Lap] = []
    exclusions: list[Exclusion] = []

    for i in range(row_count):
        row = {field: column[i] for field, column in raw.items()}
        try:
            laps.append(
                Lap(
                    driver=str(row["drv"]),
                    session=str(row["qs"]),
                    lap_number=_to_int(row.get("lap")),
                    time=_to_float(row.get("time")),
                    deleted=bool(row.get("del")),
                    is_pit_in=coerce(row.get("pin")) is not None,
                    is_pit_out=coerce(row.get("pout")) is not None,
                    s1=_to_float(row.get("s1")),
                    s2=_to_float(row.get("s2")),
                    s3=_to_float(row.get("s3")),
                    personal_best=bool(row.get("pb")),
                )
            )
        except (KeyError, ValueError, TypeError):
            exclusions.append(
                Exclusion(
                    driver=coerce(row.get("drv")),
                    session=coerce(row.get("qs")),
                    lap_number=None,
                    time=None,
                    reason=ExclusionReason.MALFORMED,
                )
            )

    return laps, exclusions
