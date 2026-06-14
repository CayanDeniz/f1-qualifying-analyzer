# F1 Qualifying Analyzer

A small command-line tool that, for a given driver, reports their best valid lap in each of Q1/Q2/Q3 and their classified qualifying position for the 2026 Australian Grand Prix.

```
Driver: HUL
  Q1 best: 1:21.024  (lap 8)
  Q2 best: 1:20.303  (lap 15)
  Q3 best: did not participate
  Classified position: 11
Loaded 353 laps · valid 243 · excluded 110 (107 null time, 3 deleted)
```

## Usage: two interfaces, one analysis engine

There are two ways to use the app. Both read from the same analysis code.

- **CLI**, the primary, fully tested interface. `python3 -m src.cli <DRIVER>`, with
  `--list-drivers`, `--quiet`, and `-f/--file`. All the input validation and
  edge-case handling lives here, and the tests exercise it.
- **Optional web UI.** Run `python3 frontend/web.py` and open
  http://127.0.0.1:8000, then pick a driver from the dropdown to see the session
  bests, derived position, and the full grid. It's a thin presentation layer in
  `frontend/` with no extra dependencies. It imports the same analysis functions
  and recomputes nothing. See [frontend/README.md](frontend/README.md) for details.

## Setup & run (one command each)

No third-party runtime dependencies. It needs Python 3.10 or newer and was developed
on 3.12.

```bash
# Run (the dataset is bundled in data/)
python3 -m src.cli HUL

# Other usage
python3 -m src.cli BOR --quiet            # drop the notes + summary line
python3 -m src.cli --list-drivers         # show valid driver codes
python3 -m src.cli HUL -f path/to/file.json   # use a different dataset

# Tests (the only dev dependency is pytest)
pip install -r requirements.txt && python3 -m pytest -q
```

Driver input is case-insensitive and trimmed, so `  hul  ` works. An unknown code
prints the available drivers and exits non-zero.

## Language & framework

Python 3, standard library only (`argparse`, `json`, `dataclasses`), with tests in
pytest. The task is file in, text out. The stdlib covers all of it, so a framework
would be cost for no benefit. Pytest is the one dev dependency, because the awkward
data rules are the part worth pinning down with tests.

## Architecture

A four-stage pipeline. Each stage is a pure function over plain data, so every stage
is testable on its own with no I/O to mock.

```
loader.load_laps → analysis.partition_valid → analysis.best_per_session
                                             → analysis.derive_grid     → cli (present)
```

- **`models.py`** holds the `Lap` and `Exclusion` dataclasses, the `ExclusionReason`
  enum, and the `coerce` helper. The source uses the *string* `"None"` rather than
  JSON `null`. `coerce` normalises that (and real null) to Python `None` at the
  boundary, so nothing downstream has to think about the sentinel.
- **`loader.py`** handles the file shape. It's column-oriented: one JSON object of
  parallel arrays, one per field, all length 353, not an array of lap objects. The
  loader checks that shape (object, non-empty, equal lengths), strips a BOM, and
  transposes column `i` of every array into one `Lap`. A whole-file problem raises
  `LoaderError`. A single unparseable row becomes a `MALFORMED` exclusion and is
  skipped rather than killing the load.
- **`analysis.py`** is `partition_valid`, `best_per_session` (the three-state
  result), and `derive_grid` (below). No I/O.
- **`cli.py`** does argument parsing, formats seconds as `M:SS.mmm` for display while
  all comparisons stay on raw seconds, and returns clean exit codes (`0` ok, `1`
  unknown driver, `2` file or parse error).

## The valid-lap rule (and why)

> A lap counts as a valid flying lap if it has a recorded time and was not deleted by
> the stewards (`time is not None and not del`).

Most in/out/prep laps already carry `time == "None"`, so they drop out on their own.
The `del` flag then removes track-limits laps that did post a time. Every dropped lap
is recorded as an `Exclusion` (`NULL_TIME`, `DELETED`, or `MALFORMED`). That one log
does two jobs: it feeds the per-session "a faster lap was deleted" note, and it feeds
the load-summary tally.

One honest caveat. On this dataset none of the three deleted laps happened to be a
driver's fastest, so the "a faster lap was deleted" note never actually appears in a
normal run. The behaviour exists and a unit test proves it, but this particular data
doesn't trigger it.

I didn't use `pb` (personal best) as the validity signal. It's a display flag, not a
legality call, and it can't express "the fastest lap was deleted". And I don't trust
`pos`, for the reason below.

## Why the position is derived

The `pos` field is documented as the classified position, but in this file all 353
values are the string `"None"`. There's nothing to read, so position has to be worked
out from the lap times instead. That's also why there's no `--verify` mode: there is
no populated field to verify against.

### How the grid is derived

The data isn't a clean 10/5/5 cut. Q3 has 9 drivers, Q2 adds 7 more, Q1 adds 4 more.
Hard-coding session sizes would be wrong, so the rule keys off progression:

1. Bucket each driver by the deepest session they entered (Q3 > Q2 > Q1). Reaching a
   later session always classifies ahead of everyone who didn't.
2. Within a bucket, rank by best valid time in that session, ascending.
3. A driver who entered a session but set no valid time there, say an aborted run,
   ranks last within their bucket.

Q3 fills the top, then Q2-only, then Q1-only, which gives a full 1..20 grid. A
regression test in `tests/test_analysis.py` pins the result against the known
finishing order, with RUS on pole.

## Assumptions & trade-offs

- `qs` is trusted as the session label. It isn't in `DATA_REFERENCE.md`, but the
  values are cleanly `Q1`/`Q2`/`Q3` and it's the only per-lap session signal.
- "Entered a session" means having any lap in it, valid or not, so an aborted run
  still counts as taking part and is told apart from "did not participate".
- Ties break by driver code so the output is deterministic. No exact tie happens in
  this dataset.
- The dataset is bundled under `data/` for one-command running. `-f` overrides it.

## Deliberately not built

I kept the scope tight on purpose. Left out:

- Trusting `pos`. It's entirely empty, so reading it would be wrong.
- A `--verify` mode. There's nothing populated to verify the derived grid against.
- Persistent or structured audit storage. Exclusions live in memory for one run,
  which is all the explainability this needs.
- Statistical uncertainty or data-quality scoring. Out of scope for a deterministic
  "best valid lap plus position" report.

The web UI in `frontend/` was a deliberate optional extra, not part of the core. The
CLI is the primary tested interface. The web layer has no extra dependencies and is
self-contained, so deleting `frontend/` leaves the core untouched.

## With more time

A few things I'd pick up next, in rough priority order:

- Confirm the `qs` meaning against `DATA_REFERENCE.md` instead of inferring it from
  the values, since `qs` is the one field the reference doesn't document.
- Break ties by who set the time first, which is the real qualifying rule, rather
  than by driver code.
- Now that the web UI is staying, move the driver-list and summary helpers into the
  analysis module so the CLI and web share one code path.
- Add a little logging for skipped or malformed rows, rather than only the in-memory
  tally.

## Use of AI

I used AI (Claude) to help build this. The design decisions are mine, the valid-lap
rule, deriving position rather than trusting the empty `pos` field, and the
deepest-session ranking. I wrote a few parts of the code myself and checked all of it
against the data.

## Data & licensing

`data/session_laptimes.json` comes from the [Tracing Insights 2026](https://github.com/TracingInsights/2026)
repository, redistributed unmodified under the Apache License 2.0. See `LICENSE` and
`NOTICE`.