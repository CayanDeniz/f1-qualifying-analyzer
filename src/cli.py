"""Command-line entry point: load -> validate -> analyse -> present."""

from __future__ import annotations

import argparse
import sys
from typing import Optional

from .analysis import (
    SESSIONS,
    SessionBest,
    SessionState,
    best_per_session,
    classified_position,
    derive_grid,
    partition_valid,
)
from .loader import LoaderError, load_laps
from .models import Exclusion, ExclusionReason, Lap

DEFAULT_FILE = "data/session_laptimes.json"


def format_time(seconds: Optional[float]) -> str:
    """Display a lap time as M:SS.mmm. Computation always stays on raw seconds."""
    if seconds is None:
        return "--:--.---"
    minutes, rest = divmod(seconds, 60)
    return f"{int(minutes)}:{rest:06.3f}"


def _render_session_line(best: SessionBest) -> list[str]:
    """Turn one session's result into its display line(s), including any 'faster but
    excluded' notes."""
    lines: list[str] = []
    label = f"  {best.session} best:"
    if best.state is SessionState.BEST_LAP:
        lap = best.best_lap
        lines.append(f"{label} {format_time(lap.time)}  (lap {lap.lap_number})")
        for exc in best.faster_excluded:
            lines.append(
                f"      note: faster lap {format_time(exc.time)} "
                f"(lap {exc.lap_number}) excluded — {exc.reason.value.lower()}"
            )
    elif best.state is SessionState.NO_VALID_LAP:
        lines.append(f"{label} no valid lap set")
    else:
        lines.append(f"{label} did not participate")
    return lines


def _summary_line(laps: list[Lap], exclusions: list[Exclusion]) -> str:
    """Build the one-line load summary tallying valid laps and exclusions by reason."""
    null_time = sum(1 for e in exclusions if e.reason is ExclusionReason.NULL_TIME)
    deleted = sum(1 for e in exclusions if e.reason is ExclusionReason.DELETED)
    malformed = sum(1 for e in exclusions if e.reason is ExclusionReason.MALFORMED)
    valid = len(laps) - null_time - deleted
    parts = [f"{null_time} null time", f"{deleted} deleted"]
    if malformed:
        parts.append(f"{malformed} malformed")
    return (
        f"Loaded {len(laps) + malformed} laps · valid {valid} · "
        f"excluded {len(exclusions)} ({', '.join(parts)})"
    )


def build_parser() -> argparse.ArgumentParser:
    """Set up the argument parser for the command-line interface."""
    parser = argparse.ArgumentParser(
        prog="qualifying-analyzer",
        description="Report a driver's best valid Q1/Q2/Q3 laps and derived grid position.",
    )
    parser.add_argument("driver", nargs="?", help="Driver code, e.g. HUL, BOR")
    parser.add_argument(
        "-f", "--file", default=DEFAULT_FILE, help=f"Dataset path (default: {DEFAULT_FILE})"
    )
    parser.add_argument(
        "--list-drivers", action="store_true", help="List available driver codes and exit"
    )
    parser.add_argument(
        "--quiet", action="store_true", help="Suppress explanation notes and the load summary"
    )
    return parser


def run(argv: Optional[list[str]] = None) -> int:
    """Run the whole pipeline for one invocation and return a process exit code."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        laps, load_exclusions = load_laps(args.file)
    except LoaderError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    valid, lap_exclusions = partition_valid(laps)
    exclusions = lap_exclusions + load_exclusions
    drivers = sorted({lap.driver for lap in laps})

    if args.list_drivers:
        print("Available drivers:", ", ".join(drivers))
        return 0

    if not args.driver:
        parser.error("a driver code is required (or use --list-drivers)")

    driver = args.driver.strip().upper()
    if driver not in drivers:
        print(f"Error: unknown driver '{driver}'.", file=sys.stderr)
        print("Available drivers:", ", ".join(drivers), file=sys.stderr)
        return 1

    grid = derive_grid(valid, laps)
    position = classified_position(driver, grid)
    bests = best_per_session(driver, valid, exclusions)

    out: list[str] = [f"Driver: {driver}"]
    for session in SESSIONS:
        session_lines = _render_session_line(bests[session])
        if args.quiet:
            session_lines = session_lines[:1]  # drop the "note:" explanation lines
        out.extend(session_lines)
    out.append(f"  Classified position: {position if position is not None else 'unknown'}")
    print("\n".join(out))

    if not args.quiet:
        print(_summary_line(laps, exclusions))

    return 0


def main() -> None:
    """Console entry point: run and exit with the returned code."""
    sys.exit(run())


if __name__ == "__main__":
    main()
