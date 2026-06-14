"""Optional local web UI for the F1 qualifying analyzer (stdlib only).

This is a THIN presentation layer. Every piece of analysis — valid-lap rule,
per-session bests, grid derivation, exclusions — comes from importing the existing
``src`` package. Nothing here re-implements or re-derives that logic; the only local
work is enumerating driver codes and tallying exclusion counts, both of which are
plain reads over the data the existing functions already return.

Run:  python3 frontend/web.py
Then open http://127.0.0.1:8000

The CLI (`python3 -m src.cli HUL`) remains the primary, tested interface; this UI
is additive and the existing app is unchanged.
"""

from __future__ import annotations

import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote

# Make the repo root importable so `src` resolves, without restructuring anything.
REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from src.analysis import (  # noqa: E402  (import after sys.path tweak, by design)
    SESSIONS,
    best_per_session,
    classified_position,
    derive_grid,
    partition_valid,
)
from src.cli import DEFAULT_FILE, format_time  # noqa: E402  reuse the CLI's time format
from src.loader import LoaderError, load_laps  # noqa: E402
from src.models import ExclusionReason  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = "127.0.0.1"
PORT = 8000


class Analyzer:
    """Loads the dataset once and exposes JSON-able views by calling src functions."""

    def __init__(self, path: str):
        """Load the dataset once and pre-compute the shared views."""
        laps, load_exclusions = load_laps(path)
        valid, lap_exclusions = partition_valid(laps)
        self.laps = laps
        self.valid = valid
        self.exclusions = lap_exclusions + load_exclusions
        self.grid = derive_grid(valid, laps)
        # Same enumeration the CLI uses (cli.py); not analysis logic.
        self.drivers = sorted({lap.driver for lap in laps})

    def summary(self) -> dict:
        """Tally the load counts (valid plus exclusions by reason) for display."""
        counts = {r: 0 for r in (ExclusionReason.NULL_TIME, ExclusionReason.DELETED,
                                 ExclusionReason.MALFORMED)}
        for exc in self.exclusions:
            counts[exc.reason] += 1
        null_time = counts[ExclusionReason.NULL_TIME]
        deleted = counts[ExclusionReason.DELETED]
        malformed = counts[ExclusionReason.MALFORMED]
        total = len(self.laps) + malformed
        return {
            "total": total,
            "valid": len(self.valid),
            "excluded": len(self.exclusions),
            "null_time": null_time,
            "deleted": deleted,
            "malformed": malformed,
        }

    def _exclusion_json(self, exc) -> dict:
        """Render one excluded lap as a JSON-able dict."""
        return {
            "time": exc.time,
            "time_display": format_time(exc.time),
            "lap": exc.lap_number,
            "reason": exc.reason.value,
        }

    def driver_json(self, driver: str) -> dict:
        """Assemble the full per-driver payload: session bests, position and summary."""
        bests = best_per_session(driver, self.valid, self.exclusions)
        sessions = {}
        for name in SESSIONS:
            best = bests[name]
            lap = best.best_lap
            sessions[name] = {
                "state": best.state.value,
                "time": lap.time if lap else None,
                "time_display": format_time(lap.time) if lap else None,
                "lap": lap.lap_number if lap else None,
                "faster_excluded": [self._exclusion_json(e) for e in best.faster_excluded],
            }
        return {
            "driver": driver,
            "position": classified_position(driver, self.grid),
            "sessions": sessions,
            "summary": self.summary(),
        }

    def grid_json(self) -> list[dict]:
        """Render the derived grid as an ordered list of position/driver dicts."""
        return [{"position": pos, "driver": drv} for pos, drv in self.grid]


class Handler(BaseHTTPRequestHandler):
    analyzer: Analyzer  # injected below

    def _send_json(self, payload, status: int = 200) -> None:
        """Write a JSON response with the given status code."""
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, filename: str, content_type: str) -> None:
        """Serve a static file from this folder, or 404 if it is missing."""
        path = os.path.join(HERE, filename)
        try:
            with open(path, "rb") as handle:
                body = handle.read()
        except FileNotFoundError:
            self._send_json({"error": f"{filename} not found"}, status=404)
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        """Route a GET request to the page or the relevant API endpoint."""
        path = self.path.split("?", 1)[0]

        if path == "/":
            self._send_file("index.html", "text/html; charset=utf-8")
        elif path == "/api/drivers":
            self._send_json(self.analyzer.drivers)
        elif path == "/api/grid":
            self._send_json(self.analyzer.grid_json())
        elif path.startswith("/api/driver/"):
            code = unquote(path[len("/api/driver/"):]).strip().upper()
            if code not in self.analyzer.drivers:
                self._send_json(
                    {"error": f"unknown driver '{code}'", "drivers": self.analyzer.drivers},
                    status=404,
                )
            else:
                self._send_json(self.analyzer.driver_json(code))
        else:
            self._send_json({"error": "not found"}, status=404)

    def log_message(self, *args) -> None:
        """Silence the default per-request console logging."""
        pass


def main() -> int:
    """Load the data, start the local server, and serve until interrupted."""
    path = os.environ.get("LAPTIMES_FILE", os.path.join(REPO_ROOT, DEFAULT_FILE))
    try:
        Handler.analyzer = Analyzer(path)
    except LoaderError as exc:
        print(f"Error loading dataset: {exc}", file=sys.stderr)
        return 2

    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as exc:
        print(
            f"Could not bind {HOST}:{PORT} ({exc.strerror}). "
            f"Is something already using port {PORT}? "
            f"Free it or set a different port in frontend/web.py.",
            file=sys.stderr,
        )
        return 1

    print(f"Serving F1 qualifying analyzer at http://{HOST}:{PORT}  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
