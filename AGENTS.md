AGENTS.md — Minimal onboarding notes for agents

Only include facts an agent would likely miss. Short, actionable lines below.

Quick commands
- Install deps: `pip install -r requirements.txt`
- Run dev server from repo root: `uvicorn api:app --reload`

Entrypoint & state
- Entrypoint: `api.py` (exposes FastAPI `app`).
- Important: `api.py` loads catalog and global state at import time (POKEMONS, MOVES, TEAM_STATES, PLAYERS). Restart the process to reset state.

Data loader quirk
- Loaders in Backend/src resolve non-absolute paths relative to the module (they expect paths like `data/pokemon.json` resolved from Backend/src). There are `data/` files at repo root and `Backend/data/` — trust the loader resolution, not your working dir.

Filesystem/package casing
- Code lives under `Backend/src/` (capital B). Some imports use `backend.src.*` (lowercase) in `api.py`; this will break on case-sensitive filesystems. If imports fail, run the app locally to confirm the correct casing.

WebSockets
- Routes: `/ws/teams` and `/ws/animations` (not shown in OpenAPI). Use `/tester-ws` to exercise both quickly.
- Payload keys are exact (see README/api): `type`, `team_label`, `team`, `player`, `player_name`, `pokemon_name`, etc.

API gotchas an agent would miss
- `/set/moves` will 404 if players are not registered. Register with `/set/vector_pokemon` or send a teams WS message first.
- `/set/vector_pokemon` normalizes a team to <=4 entries and to a list of dicts with at least `{"name": "..."}` — do not bypass this shape.
- `/set/ia_level` expects `FACIL`, `MEDIO`, or `DIFICIL` (case-insensitive). If `MEDIO` and no `profundidad` provided, `profundidad` defaults to 1.

Orquestador extension points
- Combat stubs live at `Backend/src/orquestador/` (cambio_pokemon.py, ejecutar_movimiento.py, combat_tipe.py, ia_level.py, selector_pokemones.py). `api.py` calls them via `backend.src.orquestador` — editing these is the intended integration point for combat logic.

Sprites & network
- Sprites are fetched from PokeAPI (Backend/src/sprites.py). Network failures set sprite fields to None; tests should mock sprite fetches for determinism.

What not to change lightly
- The team normalization and Player.to_dict shape — many endpoints and WS messages depend on that exact structure.
- Global in-memory state (PLAYERS, TEAM_STATES). Converting to persistent storage requires coordinated changes across the codebase.

Where to read next
- README.md (root) — quickstart and example payloads.
- api.py — authoritative behaviour and payload shapes.
- Backend/src/ — models, loaders and orquestador stubs.
