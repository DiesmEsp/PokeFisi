# PokeFisi

Fangame Pokémon con backend FastAPI y WebSockets.

## Arranque

```bash
pip install -r requirements.txt
uvicorn api:app --reload
```

- Documentación Swagger: http://127.0.0.1:8000/docs
- Cliente WebSocket de pruebas: http://127.0.0.1:8000/tester-ws

## Estructura del proyecto

```
api.py                          ← ENTRYPOINT: FastAPI, endpoints, WebSockets, estado global
main.py                         ← Demo interactivo en consola (NO es entrypoint)
backend/
├── data/
│   ├── pokemon.json            ← Catálogo de 30 Pokémon con stats, tipos, move_ids
│   └── moves.json              ← Catálogo de 23 movimientos
├── src/
│   ├── pokemon.py              ← Modelo Pokemon (from_dict, to_dict)
│   ├── player.py               ← Modelo Player (team, peso1..4, to_dict)
│   ├── calculos.py             ← Motor de cálculo de daño custom
│   ├── sprites.py              ← Carga de sprites desde PokeAPI
│   └── orquestador/            ← Lógica de combate (orquestador)
│       ├── __init__.py
│       ├── selector_pokemones.py   ← Construye equipos con 4 movimientos aleatorios
│       ├── ejecutar_movimiento.py  ← Ejecuta movimientos, llama a calculos
│       ├── cambio_pokemon.py       ← Swap posición 0 para cambio de activo
│       ├── turno.py                ← Prioridad de acciones y ejecución de turnos
│       ├── combat_tipe.py          ← Almacena tipo de combate
│       └── ia_level.py             ← Configura nivel de IA (FACIL/MEDIO/DIFICIL)
├── test_combate.py             ← Test de integración (ejecutar como módulo)
└── test_orquestador/           ← Tests unitarios del orquestador
    ├── test_selector.py
    ├── test_movimiento.py
    └── test_turno.py
```

## Endpoints REST

### Catálogo (GET)

| Ruta | Descripción |
|------|-------------|
| `GET /health` | Health check |
| `GET /pokemons` | Lista todos los Pokémon del catálogo |
| `GET /pokemons/{nombre}` | Detalle de un Pokémon |
| `GET /pokemons/{nombre}/stats` | Stats de un Pokémon |
| `GET /pokemons/{nombre}/moves` | Movimientos de un Pokémon |
| `GET /pokemons/{nombre}/sprites` | URLs de sprites |
| `GET /pokemons/{nombre}/abilities` | Habilidades de un Pokémon |
| `GET /moves` | Lista todos los movimientos |
| `GET /moves/{move_id}` | Detalle de un movimiento |
| `GET /abilities` | Habilidades únicas del catálogo |

### Estado (GET)

| Ruta | Descripción |
|------|-------------|
| `GET /state/teams` | Estado serializado de `equipo_1` y `equipo_2` |
| `GET /state/players` | Todos los jugadores registrados (serializados) |

### SET endpoints (POST)

Estos endpoints **actualizan el estado global y difunden por WebSocket (`ws/teams`)**.

| Ruta | Descripción |
|------|-------------|
| `POST /set/vector_pokemon` | Registra equipo de un jugador (Humano o IA).<br>Llama al orquestador (`selector_pokemones`), actualiza `PLAYERS` y `TEAM_STATES`, difunde por ws/teams. |
| `POST /set/moves` | Ejecuta un movimiento del jugador activo contra un objetivo.<br>Llama a `ejecutar_movimiento()`, aplica daño y efectos, sincroniza equipos. |
| `POST /set/changes` | Cambia el Pokémon activo (swap a posición 0).<br>Llama a `cambio_pokemon()`. |
| `POST /set/combat_tipe` | Informa el tipo de combate al orquestador (sin broadcast). |
| `POST /set/ia_level` | Configura nivel de IA (`FACIL`/`MEDIO`/`DIFICIL`).<br>MEDIO requiere `profundidad`; DIFICIL requiere `peso1..peso4`. |

## WebSockets

### `/ws/teams` — Sincronización de estado de equipos

El frontend puede **enviar**:

```json
{ "type": "team_update", "team_label": "equipo_1", "team": ["Torterra", "Lucario"], "player": "Jugador1" }
{ "type": "ping" }
```

El backend **difunde** automáticamente tras cada SET endpoint:

```json
{
  "type": "team_state",
  "teams": { "equipo_1": [Pokemon...], "equipo_2": [Pokemon...] },
  "players": { "Jugador1": Player, "IA_Oponente": Player }
}
```

### `/ws/animations` — Canal de animaciones

```json
{ "type": "animation_update", "player_name": "Jugador1", "animation": "idle", "pokemon_name": "Torterra" }
{ "type": "ping" }
```

## Modelo Player

`backend/src/player.py` — Objeto central del estado del jugador.

Campos:

- `name` — nombre del jugador
- `numero` — identificador numérico
- `tipo` — `"Humano"` o `"IA"`
- `nivel` — `"FACIL"`, `"MEDIO"`, `"DIFICIL"` (solo IA)
- `profundidad` — profundidad de búsqueda para IA MEDIO
- `peso1..peso4` — pesos para IA DIFICIL
- `team` — `List[Pokemon]` (activo = posición 0)
- `state` — estado general del jugador
- `metadata` — información extra
- `animation` — estado visual (sprite, animación activa)

**Importante**: `current_pokemon` fue eliminado. El Pokémon activo se determina por la posición 0 del vector `team`. El orquestador (`cambio_pokemon()`) hace el swap.

Usar `to_dict()` para serialización JSON. El constructor acepta `from_dict()` vía kwargs.

## Convenios importantes

| Aspecto | Detalle |
|---------|---------|
| **Import paths** | Los módulos del orquestador usan `from src.xxx`. `api.py` agrega `backend/` a `sys.path`. |
| **JSON data** | `Pokemon.load_all_from_json()` y `Movimiento.load_all_from_json()` resuelven rutas relativas a `backend/`. |
| **Orden SET** | `/set/vector_pokemon` debe ejecutarse **antes** de `/set/moves` o `/set/changes`, porque estos buscan al jugador en `PLAYERS`. |
| **Pokémon activo** | Siempre es `team[0]`. `turno._speed_activo()` también asume esto. |
| **4 movimientos** | Cada Pokémon recibe exactamente 4 movimientos aleatorios de sus 6 `move_ids`. |
| **Estado volátil** | Todo el estado es en memoria. Se reinicia al recargar el servidor. |
