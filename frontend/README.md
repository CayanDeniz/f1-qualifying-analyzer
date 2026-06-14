# Optional local web UI

A tiny, dependency-free browser front-end for the F1 qualifying analyzer.

## Run

```bash
python3 frontend/web.py
```

Then open **http://127.0.0.1:8000** in your browser. Pick a driver from the
dropdown to see their best valid Q1/Q2/Q3 laps, the explainability notes (e.g.
"lap 12 faster but excluded — deleted"), the derived classified position, the load
summary, and the full derived grid.

Stop the server with `Ctrl-C`. If port 8000 is already in use, the server prints a
clear message — free the port or change `PORT` near the top of `frontend/web.py`.

## Notes

- **Standard library only** — `http.server` + vanilla HTML/JS. No Flask, no CDN, no
  build step; it works fully offline.
- **The CLI remains the primary, tested interface** (`python3 -m src.cli HUL`). This
  UI is purely additive: `frontend/web.py` *imports and calls* the existing `src`
  analysis code for every result and re-implements none of it. The existing app is
  unchanged — delete the `frontend/` folder and you are exactly back to the original
  submission.
- Binds to `127.0.0.1` only (local machine), so it is not exposed on the network.
- Endpoints: `GET /api/drivers`, `GET /api/driver/<CODE>`, `GET /api/grid`.
