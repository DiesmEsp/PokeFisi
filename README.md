# PokeFisi

Proyecto base para un fangame Pokémon. Este repositorio contiene:

- `main.py`: demo interactivo en consola
- `api.py`: servidor REST, WebSocket y puerto principal del backend
- `backend/src/player.py`: modelo `Player` usado por la API y el frontend
- `backend/src/orquestador/`: stubs y puntos de extensión para la lógica del combate
- `backend/data/`: base de datos JSON (`pokemon.json` y `moves.json`)
- `requirements.txt`: dependencias para ejecutar la API

## Arranque del proyecto

Instala las dependencias e inicia el servidor con:

```bash
pip install -r requirements.txt
uvicorn api:app --reload
```

Abre la documentación de FastAPI en:

```text
http://127.0.0.1:8000/docs
```

También puedes abrir la página visual para probar los WebSockets en:

```text
http://127.0.0.1:8000/tester-ws
```

## Catálogo de endpoints HTTP

### Datos base

- `GET /health` → comprueba si la API está levantada.
- `GET /pokemons` → lista los Pokémon disponibles.
- `GET /pokemons/{nombre}` → obtiene el detalle completo de un Pokémon.
- `GET /pokemons/{nombre}/stats` → obtiene solo los stats del Pokémon.
- `GET /pokemons/{nombre}/moves` → obtiene los movimientos asignados al Pokémon.
- `GET /pokemons/{nombre}/sprites` → obtiene los sprites del Pokémon.
- `GET /pokemons/{nombre}/abilities` → obtiene las habilidades del Pokémon.
- `GET /moves` → lista todos los movimientos.
- `GET /moves/{move_id}` → obtiene un movimiento por ID.
- `GET /abilities` → lista las habilidades únicas del catálogo.

### Estado y orquestador

- `GET /state/teams` → consulta el estado actual de `equipo_1` y `equipo_2`.
- `GET /state/players` → consulta el estado serializado de los jugadores registrados.
- `POST /set/vector_pokemon` → prepara el equipo de un jugador y lo registra para el orquestador.
- `POST /set/moves` → registra el movimiento que quiere ejecutar el jugador.
- `POST /set/changes` → indica el cambio de Pokémon activo.
- `POST /set/combat_tipe` → define el tipo de combate.
- `POST /set/ia_level` → define el nivel, profundidad y configuración de la IA.

## WebSockets

Los WebSockets no aparecen en `/docs` porque Swagger/OpenAPI no los documenta.
Para probarlos, usa `tester-ws` o un cliente WebSocket.

### Canal `/ws/teams`

Se usa para sincronizar equipos y mensajes globales del combate.

Payload de ejemplo:

```json
{
  "type": "team_update",
  "team_label": "equipo_1",
  "team": [{"name": "Torterra"}, {"name": "Pikachu"}],
  "player": "Jugador1"
}
```

### Canal `/ws/animations`

Se usa para sincronizar animaciones, sprites y el estado visual del jugador.

Payload de ejemplo:

```json
{
  "type": "animation_update",
  "player_name": "Jugador1",
  "player": true,
  "animation": "idle",
  "direction": "front",
  "pokemon_name": "Torterra"
}
```

## Modelo `Player`

`backend/src/player.py` contiene la clase `Player`, que actúa como el objeto
central del estado del jugador.

Campos principales:

- `name`: nombre del jugador
- `numero`: número identificador
- `tipo`: `Humano` o `IA`
- `nivel`: `FACIL`, `MEDIO` o `DIFICIL`
- `profundidad`: profundidad para IA
- `team`: equipo del jugador
- `current_pokemon`: Pokémon activo
- `state`: estado del jugador
- `metadata`: información extra
- `animation`: estado visual para el frontend

Se recomienda usar `to_dict()` cuando necesites enviar el jugador por JSON.

## Orquestador

La carpeta `backend/src/orquestador/` contiene stubs base para que el equipo
pueda implementar la lógica del combate de forma gradual.

Archivos:

- `__init__.py`: punto de entrada y exportador de las funciones base.
- `cambio_pokemon.py`: stub para cambiar de Pokémon.
- `combat_tipe.py`: stub para definir el tipo de combate.
- `ejecutar_movimiento.py`: stub para ejecutar movimientos.
- `ia_level.py`: stub para configurar la IA.
- `selector_pokemones.py`: stub para seleccionar o validar el equipo.

Estos archivos están listos para ser editados por cada miembro del equipo.

## Sugerencia para el equipo

- Si vas a trabajar en la lógica de combate, empieza por `backend/src/orquestador/`.
- Si vas a trabajar en estado del jugador o serialización, revisa `backend/src/player.py`.
- Si vas a trabajar en la integración con el frontend, revisa `api.py` y los WebSockets.
- Si necesitas datos del catálogo, usa los endpoints HTTP y/o `backend/data/*.json`.
