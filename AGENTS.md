# AGENTS.md

## Entry Points
- `api.py` is the real backend entrypoint. It owns the FastAPI app, HTTP endpoints, both WebSocket channels, and the in-memory global state (`TEAM_STATES`, `PLAYERS`).
- `main.py` is only an interactive console demo; do not treat it as the app entrypoint.
- Combat/orchestrator logic lives under `backend/src/orquestador/`; core models and calculations live under `backend/src/`.
- Catalog data is in `backend/data/pokemon.json` and `backend/data/moves.json`.

## Setup And Run
- Install only from `requirements.txt`: `pip install -r requirements.txt`
- Run the API from the repo root: `uvicorn api:app --reload`
- Use `http://127.0.0.1:8000/docs` for HTTP endpoints and `http://127.0.0.1:8000/tester-ws` for the built-in WebSocket tester.

## Verification
- There is no configured `pytest` suite or CI in this repo. The checked-in tests are standalone scripts.
- On Windows PowerShell, force UTF-8 for these scripts or they can fail only while printing Unicode: `$env:PYTHONIOENCODING='utf-8'`
- Run focused checks from the repo root:
  - `python test_orquestador\test_selector.py`
  - `python test_orquestador\test_movimiento.py`
  - `python test_orquestador\test_turno.py`
  - `python -m backend.test_combate`

## Path And Import Quirks
- Keep JSON loader calls in the existing form (`"data/pokemon.json"`, `"data/moves.json"`). `Pokemon.load_all_from_json()` and `Movimiento.load_all_from_json()` resolve them relative to `backend/`, not the repository root.
- The standalone orchestrator test scripts manually add both `backend/` and `backend/src/` to `sys.path` so imports like `from src.pokemon ...` and `from orquestador...` both work. Preserve that pattern if you add similar scripts.
- `backend/test_combate.py` works as a module (`python -m backend.test_combate`), not as `python backend\test_combate.py`.

## Combat And State Conventions
- `/set/vector_pokemon` must run before `/set/moves` or `/set/changes`; those endpoints look up players from the in-memory `PLAYERS` registry populated during team setup.
- The active Pokemon is represented by team position `0`. `cambio_pokemon()` swaps list positions and then recomputes each member's `activo` flag; it does not just update metadata.
- `turno._speed_activo()` also assumes the active Pokemon is `team[0]`, so preserving list order matters.
- `Player.set_team()` normalizes entries but only guarantees `name` survives. When you need stats, HP, abilities, or `activo`, pass the full dictionaries produced by the selector/orchestrator paths, not bare names.
- API state is process-local and reset on server reload because `POKEMONS`, `MOVES`, `TEAM_STATES`, and `PLAYERS` are module globals in `api.py`.

## External Dependency Quirk
- `Pokemon.load_sprite_urls()` calls PokeAPI live through `backend/src/sprites.py` with a 10 second timeout and falls back to `None` sprite URLs on network failure. Tests or endpoints that touch sprites are not fully offline.
