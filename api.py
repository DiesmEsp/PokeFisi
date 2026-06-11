"""API REST y WebSocket para PokeFisi.

Este archivo es el **punto de entrada del backend** y el núcleo de la
comunicación entre frontend, orquestador y WebSockets.

=== Arquitectura general ===

  Frontend  ──SET──▶  api.py  ──llama──▶  Orquestador (backend/src/orquestador/)
      │                                      │
      │                                      │ (procesa, calcula, coordina)
      │                                      ▼
      │                                Devuelve resultado
      │                                      │
      ◀──────── ws/teams ────────────────────┘

  Los endpoints **SET** solo informan al orquestador que algo ocurrió.
  El orquestador procesa y el resultado se difunde al frontend vía
  ``ws/teams`` con el estado completo actualizado.

=== Responsabilidades de cada capa ===

1. **GETs** (/pokemons, /moves, /abilities, /sprites):
   Lectura del catálogo. Solo lectura, inmutable.

2. **SETs** (/set/vector_pokemon, /set/moves, /set/changes,
   /set/combat_tipe, /set/ia_level):
   - Reciben el payload del frontend
   - Lo reenvían al orquestador (funciones en ``backend/src/orquestador/``)
   - Aplican el resultado devuelto al estado global (``PLAYERS``, ``TEAM_STATES``)
   - Difunden el estado completo por ``ws/teams``

3. **WebSockets**:
   - ``/ws/teams``: canal de difusión del estado completo de equipos y
     jugadores. Se emite automáticamente tras cada SET.
   - ``/ws/animations``: canal para sincronizar sprites y el booleano
     ``player`` que indica quién ejecuta la acción.

=== Sincronización de estado ===

El estado global se mantiene en:
- ``PLAYERS``: ``Dict[str, Player]`` → estado de cada jugador (team como
  ``List[Pokemon]``, nivel, pesos, etc.)
- ``TEAM_STATES``: ``Dict[str, List[Dict]]`` → version serializada de ambos
  equipos para envío rápido por WebSocket.
- ``_PLAYER_TEAM``: ``Dict[str, str]`` → mapeo jugador → equipo para saber
  qué lado de ``TEAM_STATES`` actualizar tras un cambio.

Después de cada SET que modifica el estado, se llama a
``_broadcast_team_state()`` que construye el mensaje completo y lo difunde.

Flujo de uso recomendado para el equipo:
1. Usa /pokemons, /moves, /abilities para leer datos del catálogo.
2. Usa /set/vector_pokemon para preparar el equipo inicial de un jugador.
3. Usa /set/moves para indicar qué movimiento se quiere ejecutar.
4. Usa /set/changes para cambiar el Pokémon activo.
5. Usa /set/combat_tipe y /set/ia_level para configurar el modo de combate.
6. Usa /ws/teams y /ws/animations para sincronizar el estado con el frontend.

Nota importante:
- Los WebSockets no aparecen en /docs porque Swagger/OpenAPI no los documenta.
- Para probarlos, usa un cliente WebSocket o la pantalla de prueba /tester-ws.
"""

from __future__ import annotations

import random
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse

# Asegurar que backend/ esté en sys.path para las importaciones
# del orquestador (que usan from src.xxx en lugar de backend.src.xxx)
_backend_path = str(Path(__file__).resolve().parent / "backend")
if _backend_path not in sys.path:
    sys.path.insert(0, _backend_path)

from backend.src.movimiento import Movimiento
from backend.src.orquestador import cambio_pokemon as orc_cambio_pokemon
from backend.src.orquestador import combat_tipe as orc_combat_tipe
from backend.src.orquestador import ejecutar_movimiento as orc_ejecutar_movimiento
from backend.src.orquestador import ia_level as orc_ia_level
from backend.src.orquestador import selector_pokemones as orc_selector_pokemones
from backend.src.orquestador.ia_router import decidir_accion_ia as orc_decidir_accion_ia
from backend.src.orquestador.turno import crear_accion as orc_crear_accion
from backend.src.orquestador.turno import ejecutar_turno as orc_ejecutar_turno
from backend.src.player import Player
from backend.src.pokemon import Pokemon

app = FastAPI(
    title="PokeFisi API",
    description=(
        "API para el proyecto PokeFisi. "
        "Incluye lectura de datos de Pokémon, configuración del orquestador y "
        "canales en tiempo real para equipos y animaciones."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Permite que tu localhost:5173 se conecte
    allow_credentials=True,
    allow_methods=["*"],  # Permite los métodos POST, GET, OPTIONS
    allow_headers=["*"],
)
# Carga inicial del catálogo de datos. Estas listas son de solo lectura y se usan
# como fuente de verdad para los endpoints HTTP y para resolver sprites/moves.
POKEMONS: List[Pokemon] = Pokemon.load_all_from_json("data/pokemon.json")
MOVES: List[Movimiento] = Movimiento.load_all_from_json("data/moves.json")

# Estado global del combate. Aquí se guardan los equipos de cada lado del combate.
TEAM_STATES: Dict[str, List[Dict[str, Any]]] = {"equipo_1": [], "equipo_2": []}

# Registro global de jugadores. Se usa para conservar la información del jugador
# entre peticiones HTTP y mensajes WebSocket.
# Cada valor es un objeto ``Player`` cuyo ``team`` es ``List[Pokemon]`` (objetos reales,
# no dicts). Esto permite que el orquestador llame métodos como ``recibir_dano()``
# o ``esta_consciente()`` directamente sobre los miembros del equipo.
PLAYERS: Dict[str, Player] = {}

# Mapeo de nombre de jugador a su team_label ("equipo_1" o "equipo_2").
# Se actualiza en /set/vector_pokemon y se usa para sincronizar TEAM_STATES
# cuando el orquestador devuelve equipos modificados.
# Sin este mapeo, no sabríamos qué lado de TEAM_STATES actualizar tras un
# /set/moves o /set/changes.
_PLAYER_TEAM: Dict[str, str] = {}


class ConnectionManager:
    """Administra conexiones WebSocket por canal.

    Cada canal tiene su propia lista de clientes conectados. Esto permite que
    el backend haga broadcast a todos los clientes que estén escuchando un tema
    específico, sin mezclar equipos con animaciones.
    """

    def __init__(self) -> None:
        self.active_connections: Dict[str, List[WebSocket]] = {
            "teams": [],
            "animations": [],
        }

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        """Acepta una conexión y la guarda en el canal correspondiente."""
        await websocket.accept()
        self.active_connections[channel].append(websocket)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        """Elimina una conexión cerrada de la lista del canal."""
        if websocket in self.active_connections[channel]:
            self.active_connections[channel].remove(websocket)

    async def broadcast(self, channel: str, message: Dict[str, Any]) -> None:
        """Envía un mensaje JSON a todos los clientes conectados a un canal."""
        for websocket in list(self.active_connections[channel]):
            try:
                await websocket.send_json(message)
            except Exception:
                self.disconnect(channel, websocket)


manager = ConnectionManager()


def _find_pokemon_by_name(nombre: str) -> Optional[Pokemon]:
    """Busca un Pokémon por nombre exacto, ignorando mayúsculas/minúsculas."""
    lower_name = nombre.strip().lower()
    for pokemon in POKEMONS:
        if pokemon.name.lower() == lower_name:
            return pokemon
    return None


def _find_move_by_id(move_id: int) -> Optional[Movimiento]:
    """Busca un movimiento por su ID numérico."""
    for move in MOVES:
        if move.id == move_id:
            return move
    return None


def _serialize_pokemon(pokemon: Pokemon, include_moves: bool = False) -> Dict[str, Any]:
    """Convierte un Pokémon a un diccionario serializable.

    Parámetro include_moves:
    - Si es True, además de los datos básicos del Pokémon, se agregan sus
      movimientos resueltos desde el catálogo global.
    """
    result = pokemon.to_dict()
    if include_moves:
        pokemon.resolve_moves(MOVES)
        result["moves"] = [move.to_dict() for move in pokemon.moves]
    return result


def _build_full_pokemon_payload(item: Any) -> Dict[str, Any]:
    """Convierte un miembro del equipo en un objeto Pokémon completo.

    Acepta:
    - strings con el nombre del Pokémon
    - diccionarios con `name`

    Si el Pokémon existe en el catálogo, el resultado se enriquece con:
    - stats
    - abilities
    - sprites
    - movimientos resueltos
    - estado actual

    La selección final de movimientos se hace en el backend: si el Pokémon trae
    más de 4 ataques disponibles, se eligen 4 aleatoriamente para el payload
    que se envía al frontend y al orquestador.

    Si el diccionario ya trae campos personalizados, estos se conservan y
    sobrescriben lo que venga del catálogo cuando sea necesario.
    """
    if isinstance(item, str):
        name = item
        custom_payload: Dict[str, Any] = {}
    elif isinstance(item, dict):
        if not item.get("name"):
            raise HTTPException(status_code=400, detail="Cada objeto pokemon debe incluir 'name'")
        name = str(item.get("name"))
        custom_payload = dict(item)
    else:
        raise HTTPException(status_code=400, detail="Cada objeto pokemon debe ser un string o un diccionario con 'name'")

    pokemon = _find_pokemon_by_name(name)
    if pokemon is None:
        if isinstance(item, dict):
            return custom_payload
        return {"name": name}

    pokemon.load_sprite_urls()
    pokemon.resolve_moves(MOVES)

    selected_move_ids = list(custom_payload.get("move_ids", pokemon.move_ids))
    if "move_ids" not in custom_payload and len(selected_move_ids) > 4:
        selected_move_ids = random.sample(selected_move_ids, 4)

    selected_moves = [move for move in pokemon.moves if move.id in selected_move_ids]

    full_payload = pokemon.to_dict()
    full_payload["move_ids"] = selected_move_ids
    full_payload["moves"] = [move.to_dict() for move in selected_moves]
    full_payload.update(custom_payload)
    return full_payload


def _normalize_team_payload(team_payload: Any) -> List[Dict[str, Any]]:
    """Normaliza el payload de equipos y lo deja listo para usar en la API y WebSockets.

    El frontend puede enviar:
    - una lista de strings: ["Torterra", "Pikachu"]
    - una lista de diccionarios: [{"name": "Torterra", ...}]

    En ambos casos, la salida siempre será una lista de diccionarios con la
    información completa del Pokémon cuando exista en el catálogo.
    """
    if not isinstance(team_payload, list):
        raise HTTPException(status_code=400, detail="El vector debe ser una lista")
    if len(team_payload) > 4:
        raise HTTPException(status_code=400, detail="El vector admite maximo 4 pokemons")

    return [_build_full_pokemon_payload(item) for item in team_payload]


def _build_player_from_payload(payload: Dict[str, Any]) -> Player:
    """Construye o reutiliza un Player a partir de un payload HTTP.

    Este método es el puente entre la petición y el objeto Player. Permite que
    el equipo use el mismo modelo tanto desde REST como desde WebSocket, sin
    repetir lógica.
    """
    player_name = payload.get("player") or payload.get("name")
    if not player_name:
        raise HTTPException(status_code=400, detail="Debe indicar el nombre del jugador")

    existing = PLAYERS.get(player_name)
    if existing is not None:
        player = existing
    else:
        player = Player(
            name=player_name,
            number=int(payload.get("numero", payload.get("number", 1))),
            tipo=str(payload.get("tipo", payload.get("type", "Humano"))),
            nivel=str(payload.get("nivel", payload.get("level", "FACIL"))).upper() if str(payload.get("tipo", payload.get("type", "Humano"))).lower() == "ia" else None,
            profundidad=payload.get("profundidad", payload.get("depth")),
            peso1=payload.get("peso1"),
            peso2=payload.get("peso2"),
            peso3=payload.get("peso3"),
            peso4=payload.get("peso4"),
        )
        PLAYERS[player_name] = player

    player.numero = int(payload.get("numero", payload.get("number", player.numero)))
    tipo_nuevo = str(payload.get("tipo", payload.get("type", player.tipo)))
    if tipo_nuevo != player.tipo:
        player.tipo = tipo_nuevo

    # Aplicar configuración de IA (con reglas MEDIO/DIFICIL) si viene en el payload
    if payload.get("nivel") or payload.get("level"):
        nivel_raw = str(payload.get("nivel") or payload.get("level") or "FACIL").upper()
        player.nivel = nivel_raw if player.tipo == "IA" else None
        if player.nivel == "MEDIO":
            player.profundidad = int(payload.get("profundidad", payload.get("depth", player.profundidad or 1)))
            player.peso1 = player.peso2 = player.peso3 = player.peso4 = None
        elif player.nivel == "DIFICIL":
            player.profundidad = None
            player.peso1 = payload.get("peso1")
            player.peso2 = payload.get("peso2")
            player.peso3 = payload.get("peso3")
            player.peso4 = payload.get("peso4")
        else:
            player.profundidad = None
            player.peso1 = player.peso2 = player.peso3 = player.peso4 = None
    return player


def _get_or_create_player(name: str, tipo: str = "Humano") -> Player:
    """Obtiene un Player existente o crea uno nuevo si no existe."""
    player = PLAYERS.get(name)
    if player is None:
        player = Player(name=name, number=1, tipo=tipo)
        PLAYERS[name] = player
    return player


def _resolve_animation_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Resuelve el payload de animación y devuelve datos útiles para el frontend.

    Si el payload incluye un nombre de Pokémon, se busca el Pokémon en el catálogo
    y se cargan sus sprites remotos. Si no lo incluye, se devuelve el payload
    original tal cual. Esto permite que el frontend envíe sprites ya preparados
    cuando no quiera depender del catálogo local.
    """
    pokemon_name = payload.get("pokemon_name") or payload.get("pokemon") or payload.get("name")
    if not pokemon_name:
        return {
            "name": payload.get("name"),
            "sprites": payload.get("sprites", {}),
        }

    pokemon = _find_pokemon_by_name(str(pokemon_name))
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokemon no encontrado")

    pokemon.load_sprite_urls()
    return {
        "name": pokemon.name,
        "sprites": pokemon.sprite_urls,
    }


async def _broadcast_team_state(
    updated_team_label: str = "",
    updated_player: str = "",
) -> None:
    """Construye el estado completo de equipos y jugadores y lo difunde por ws/teams.

    Este es el **único punto de salida** del estado hacia el frontend.
    Todos los cambios (SETs, WebSocket) confluyen aquí para generar un
    mensaje con la misma estructura predecible.

    Formato del mensaje:
    ```json
    {
      "type": "team_update",
      "teams": {
        "equipo_1": [ { "name": "...", "stats": {...}, "moves": [...],
                        "current_hp": ..., "activo": true }, ... ],
        "equipo_2": [ ... ]
      },
      "players": {
        "Jugador1": { "name": "...", "tipo": "...", "nivel": "...",
                      "profundidad": ..., "peso1": ..., "team": [...] },
        ...
      },
      "updated_team_label": "equipo_1",
      "updated_player": "Jugador1"
    }
    ```
    """
    players_serialized = {
        name: player.to_dict() for name, player in PLAYERS.items()
    }
    message: Dict[str, Any] = {
        "type": "team_update",
        "teams": dict(TEAM_STATES),
        "players": players_serialized,
        "updated_team_label": updated_team_label,
        "updated_player": updated_player,
    }
    await manager.broadcast("teams", message)


def _update_team_state_for_player(player_name: str) -> None:
    """Actualiza TEAM_STATES con el equipo serializado del jugador.

    Toma el equipo actual del ``Player`` (que es ``List[Pokemon]``), lo
    serializa a ``List[Dict]`` (llamando ``to_dict()`` en cada Pokemon), y
    guarda el resultado en la entrada correspondiente de ``TEAM_STATES``
    según el mapeo ``_PLAYER_TEAM``.

    Solo actualiza si el jugador tiene un ``team_label`` registrado
    (es decir, si ya pasó por ``/set/vector_pokemon``).
    """
    team_label = _PLAYER_TEAM.get(player_name)
    if team_label is None:
        return
    player = PLAYERS.get(player_name)
    if player is None:
        return
    TEAM_STATES[team_label] = [
        p.to_dict() for p in player.team
    ]


@app.get("/health", summary="Comprobar estado de la API")
async def health() -> Dict[str, str]:
    """Endpoint de salud para comprobar si el servidor está levantado."""
    return {"status": "ok"}


@app.get("/pokemons", summary="Listar pokemons")
async def list_pokemons() -> List[Dict[str, Any]]:
    """Devuelve una lista corta de todos los Pokémon disponibles.

    Se recomienda usar esto si el frontend solo necesita la lista inicial para
    desplegar tarjetas, nombres o filtros.
    """
    return [
        {
            "name": pokemon.name,
            "level": pokemon.level,
            "types": pokemon.types,
            "gender": pokemon.gender,
            "genderless": pokemon.genderless,
            "state": pokemon.state,
            "move_ids": pokemon.move_ids,
        }
        for pokemon in POKEMONS
    ]


@app.get("/pokemons/{nombre}", summary="Obtener pokemon por nombre")
async def get_pokemon(nombre: str) -> Dict[str, Any]:
    """Devuelve el detalle completo de un Pokémon y sus movimientos si corresponde."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokemon no encontrado")
    return _serialize_pokemon(pokemon, include_moves=True)


@app.get("/pokemons/{nombre}/stats", summary="Obtener stats del pokemon")
async def get_pokemon_stats(nombre: str) -> Dict[str, Any]:
    """Devuelve únicamente los stats del Pokémon solicitado."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokemon no encontrado")
    return {
        "name": pokemon.name,
        "stats": pokemon.stats,
        "current_hp": pokemon.current_hp,
    }


@app.get("/pokemons/{nombre}/moves", summary="Obtener movimientos del pokemon")
async def get_pokemon_moves(nombre: str) -> Dict[str, Any]:
    """Devuelve la lista de movimientos que el Pokémon tiene asignados."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokemon no encontrado")
    pokemon.resolve_moves(MOVES)
    return {
        "name": pokemon.name,
        "moves": [move.to_dict() for move in pokemon.moves],
    }


@app.get("/pokemons/{nombre}/sprites", summary="Obtener sprites del pokemon")
async def get_pokemon_sprites(nombre: str) -> Dict[str, Any]:
    """Devuelve los sprites resueltos para un Pokémon concreto."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokemon no encontrado")
    pokemon.load_sprite_urls()
    return {
        "name": pokemon.name,
        "sprites": pokemon.sprite_urls,
    }


@app.get("/pokemons/{nombre}/abilities", summary="Obtener habilidades del pokemon")
async def get_pokemon_abilities(nombre: str) -> Dict[str, Any]:
    """Devuelve la lista de habilidades del Pokémon solicitado."""
    pokemon = _find_pokemon_by_name(nombre)
    if pokemon is None:
        raise HTTPException(status_code=404, detail="Pokemon no encontrado")
    return {
        "name": pokemon.name,
        "abilities": pokemon.abilities,
    }


@app.get("/moves", summary="Listar movimientos")
async def list_moves() -> List[Dict[str, Any]]:
    """Devuelve todos los movimientos disponibles del catálogo."""
    return [move.to_dict() for move in MOVES]


@app.get("/moves/{move_id}", summary="Obtener movimiento por ID")
async def get_move(move_id: int) -> Dict[str, Any]:
    """Devuelve un movimiento concreto usando su ID numérico."""
    move = _find_move_by_id(move_id)
    if move is None:
        raise HTTPException(status_code=404, detail="Movimiento no encontrado")
    return move.to_dict()


@app.get("/abilities", summary="Listar habilidades unicas")
async def list_abilities() -> Dict[str, Any]:
    """Devuelve el conjunto único de habilidades de todos los Pokémon."""
    unique = sorted({ability for pokemon in POKEMONS for ability in pokemon.abilities})
    return {"abilities": unique}


@app.get("/state/teams", summary="Consultar estado de los equipos")
async def get_team_state() -> Dict[str, Any]:
    """Consulta el estado global actual de ambos equipos."""
    return {"teams": TEAM_STATES}


@app.get("/state/players", summary="Consultar jugadores registrados")
async def get_players_state() -> Dict[str, Any]:
    """Devuelve una copia serializable de todos los jugadores registrados."""
    return {"players": {name: player.to_dict() for name, player in PLAYERS.items()}}


@app.post("/set/vector_pokemon", summary="Enviar vector de pokemons al orquestador")
async def set_vector_pokemon(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Prepara un equipo para el orquestador.

    === Flujo ===
    1. El frontend envía los nombres de los Pokémon (o nada si es IA).
    2. Se llama a ``selector_pokemones()`` (orquestador) que construye los
       objetos Pokemon con 4 movimientos aleatorios cada uno.
    3. Se guarda el equipo en ``Player.team`` (como ``List[Pokemon]``).
    4. Se actualiza ``TEAM_STATES`` con la versión serializada.
    5. Se registra el mapeo ``jugador → team_label`` en ``_PLAYER_TEAM``.
    6. Se difunde el estado completo por ``ws/teams``.

    === Payload esperado ===
    ```json
    {
      "team_label": "equipo_1",
      "player": "Jugador1",
      "tipo": "Humano",
      "team": ["Torterra", "Lucario", "Garchomp"]
    }
    ```
    Para IA (selección aleatoria):
    ```json
    {
      "team_label": "equipo_1",
      "player": "IA_Oponente",
      "tipo": "IA",
      "nivel": "FACIL"
    }
    ```
    """
    team_label = str(payload.get("team_label", "equipo_1"))
    if team_label not in TEAM_STATES:
        raise HTTPException(status_code=400, detail="team_label debe ser equipo_1 o equipo_2")

    raw_team = payload.get("team", [])

    player = _build_player_from_payload(payload)

    # Se llama al orquestador para que construya el equipo completo
    # (incluye selección aleatoria de 4 movimientos y equipo aleatorio si es IA).
    equipo_completo = orc_selector_pokemones(player=player.to_dict(), team=raw_team, payload=payload)
    player.set_team(equipo_completo)
    TEAM_STATES[team_label] = [p.to_dict() for p in player.team]

    # Registrar mapeo jugador → equipo para sincronización futura
    # (necesario para /set/moves y /set/changes)
    _PLAYER_TEAM[player.name] = team_label

    await _broadcast_team_state(
        updated_team_label=team_label,
        updated_player=player.name,
    )

    return {
        "status": "ok",
        "team_label": team_label,
        "team": [p.to_dict() for p in player.team],
        "player": player.to_dict(),
    }


@app.post("/set/moves", summary="Enviar un movimiento al orquestador")
async def set_move(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Registra el movimiento que desea ejecutar el jugador.

    === Flujo ===
    1. El frontend indica qué jugador ataca, con qué movimiento y a quién.
    2. Se llama a ``ejecutar_movimiento()`` (orquestador).
    3. El orquestador calcula daño, estados, etc. y devuelve los equipos
       actualizados (con HP modificado, estados, etc.).
    4. Se actualizan los objetos ``Player`` en ``PLAYERS`` y ``TEAM_STATES``.
    5. Se difunde el estado completo por ``ws/teams``.

    === Payload esperado ===
    ```json
    {
      "move": "Terremoto",
      "player": "Jugador1",
      "target": "IA_Oponente"
    }
    ```

    NOTA: Este endpoint **no modifica nada por sí mismo**. Solo llama al
    orquestador y aplica el resultado. Todos los cálculos (daño, precisión,
    estados, KO) los realiza el orquestador.
    """
    data = payload or {}
    move = data.get("move")
    player_name = data.get("player")
    target_name = data.get("target")

    if not move:
        raise HTTPException(status_code=400, detail="Debe indicar el movimiento ('move') en el payload")
    if not player_name or not target_name:
        raise HTTPException(status_code=400, detail="Debe indicar el atacante ('player') y el objetivo ('target')")

    attacker_obj = PLAYERS.get(player_name)
    defender_obj = PLAYERS.get(target_name)

    if not attacker_obj:
        raise HTTPException(status_code=404, detail=f"Atacante '{player_name}' no existe. Usa /set/vector_pokemon primero.")
    if not defender_obj:
        raise HTTPException(status_code=404, detail=f"Defensor '{target_name}' no existe. Usa /set/vector_pokemon primero.")

    attacker_data = attacker_obj.to_dict()
    defender_data = defender_obj.to_dict()

    resultado_orquestador = orc_ejecutar_movimiento(
        player=attacker_data, 
        move=move, 
        target=defender_data, 
        payload=data
    )

    attacker_obj.set_team(resultado_orquestador["player_actualizado"]["team"])
    defender_obj.set_team(resultado_orquestador["target_actualizado"]["team"])

    # Sincronizar TEAM_STATES con los cambios realizados por el orquestador
    _update_team_state_for_player(player_name)
    _update_team_state_for_player(target_name)

    await _broadcast_team_state(
        updated_team_label=_PLAYER_TEAM.get(player_name, ""),
        updated_player=player_name,
    )

    # ── Aprendizaje post-batalla: si alguien KO, notificar a la IA evolutiva ──
    if resultado_orquestador.get("ko"):
        try:
            from src.bots.bot3 import learn_from_battle as learn_evo
        except ImportError:
            learn_evo = None

        if learn_evo is not None:
            for nombre_ia, obj_ia in [(player_name, attacker_obj), (target_name, defender_obj)]:
                if obj_ia.tipo == "IA" and obj_ia.nivel == "DIFICIL":
                    propio_total = sum(p.current_hp for p in obj_ia.team)
                    propio_max = sum(p.stats.get("hp", 1) for p in obj_ia.team)
                    otro = defender_obj if nombre_ia == player_name else attacker_obj
                    rival_total = sum(p.current_hp for p in otro.team)
                    rival_max = sum(p.stats.get("hp", 1) for p in otro.team)
                    gano = rival_total == 0 and propio_total > 0
                    learn_evo(gano, propio_total, rival_total, propio_max, rival_max)

    return {
        "status": "ok",
        "move": move,
        "player": attacker_obj.to_dict(),
        "target": defender_obj.to_dict(),
        "resultado_turno": resultado_orquestador
    }


@app.post("/set/changes", summary="Enviar cambio de pokemon al orquestador")
async def set_changes(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Cambia el Pokémon activo y procesa un turno completo contra el rival.

    === Flujo (vs IA) ===
    1. El frontend indica a qué Pokémon quiere cambiar y quién es el rival.
    2. Se obtiene la decisión de la IA vía ``ia_router``.
    3. Se arman ambas acciones (cambio humano + acción IA) y se envían a
       ``ejecutar_turno()``, que resuelve prioridad (cambio siempre primero).
    4. El ataque del rival impacta al **nuevo** Pokémon que acaba de entrar.
    5. Se aplican daños residuales por estados y se actualizan los estados globales.
    6. Se devuelve la **misma estructura** que ``/set/moves``.

    === Payload esperado ===
    ```json
    {
      "player": "Jugador1",
      "to_pokemon": "Lucario",
      "target": "IA_Oponente"
    }
    ```

    Si no se envía ``target``, se auto-detecta al oponente registrado.
    """
    data = payload or {}
    player_name = data.get("player")
    to_pokemon = data.get("to_pokemon") or data.get("pokemon")
    target_name = data.get("target")

    if not player_name or not to_pokemon:
        raise HTTPException(status_code=400, detail="Debe indicar player y to_pokemon")

    player_obj = PLAYERS.get(player_name)
    if not player_obj:
        raise HTTPException(
            status_code=404,
            detail=f"Jugador '{player_name}' no existe. Usa /set/vector_pokemon primero.",
        )

    # ── Auto-detectar oponente si no se especificó ──
    if not target_name:
        for name in PLAYERS:
            if name != player_name:
                target_name = name
                break

    defender_obj = PLAYERS.get(target_name) if target_name else None

    # ── Ruta rápida: sin oponente IA → swap simple (PvP / sin rival) ──
    if not defender_obj or defender_obj.tipo.upper() != "IA":
        player_data = player_obj.to_dict()
        equipo_actualizado = orc_cambio_pokemon(
            player=player_data,
            from_pokemon=data.get("from_pokemon"),
            to_pokemon=to_pokemon,
            payload=data,
        )
        player_obj.set_team(equipo_actualizado)
        _update_team_state_for_player(player_name)
        await _broadcast_team_state(
            updated_team_label=_PLAYER_TEAM.get(player_name, ""),
            updated_player=player_name,
        )
        return {
            "status": "ok",
            "move": f"cambio → {to_pokemon}",
            "player": player_obj.to_dict(),
            "target": defender_obj.to_dict() if defender_obj else None,
            "resultado_turno": {
                "atacante": player_obj.team[0].to_dict() if player_obj.team else {},
                "defensor": defender_obj.team[0].to_dict() if defender_obj and defender_obj.team else None,
                "daño": 0,
                "mensajes": [f"{player_name} cambió a {to_pokemon}."],
                "ko": False,
                "turno_interrumpido": False,
                "player_actualizado": player_obj.to_dict(),
                "target_actualizado": defender_obj.to_dict() if defender_obj else None,
            },
        }

    # ══════════════════════════════════════════════════════════════════
    # Ruta completa: vs IA → turno completo (cambio + acción rival)
    # ══════════════════════════════════════════════════════════════════
    attacker_data = player_obj.to_dict()
    defender_data = defender_obj.to_dict()

    # Si el jugador ya está debilitado, el cambio es forzado y no gasta un turno.
    # En ese caso no debemos permitir que la IA ataque al Pokémon que entra.
    if attacker_data["team"][0].get("current_hp", 0) <= 0:
        equipo_actualizado = orc_cambio_pokemon(
            player=attacker_data,
            from_pokemon=data.get("from_pokemon"),
            to_pokemon=to_pokemon,
            payload=data,
        )
        player_obj.set_team(equipo_actualizado)
        _update_team_state_for_player(player_name)
        await _broadcast_team_state(
            updated_team_label=_PLAYER_TEAM.get(player_name, ""),
            updated_player=player_name,
        )

        return {
            "status": "ok",
            "move": f"cambio obligatorio → {to_pokemon}",
            "player": player_obj.to_dict(),
            "target": defender_obj.to_dict(),
            "resultado_turno": {
                "atacante": player_obj.team[0].to_dict() if player_obj.team else {},
                "defensor": defender_obj.team[0].to_dict() if defender_obj and defender_obj.team else None,
                "daño": 0,
                "mensajes": [
                    f"Cambio obligatorio: {player_name} envió a {to_pokemon}.",
                    "La IA no puede atacar al nuevo Pokémon inmediatamente.",
                ],
                "ko": False,
                "turno_interrumpido": False,
                "player_actualizado": player_obj.to_dict(),
                "target_actualizado": defender_obj.to_dict() if defender_obj else None,
            },
        }

    # Acción del jugador: cambio de Pokémon
    accion_cambio = orc_crear_accion(attacker_data, "cambio", to_pokemon, defender_data)

    # Acción de la IA: pedir decisión al bot correspondiente
    decision_ia = orc_decidir_accion_ia(defender_data, attacker_data)
    accion_rival = orc_crear_accion(
        defender_data, decision_ia["tipo"], decision_ia["valor"], attacker_data
    )

    # Ejecutar turno completo (cambio con prioridad → luego acción IA)
    resultados = orc_ejecutar_turno(accion_cambio, accion_rival)

    # Recopilar mensajes y daño (misma lógica que /set/moves)
    mensajes_turno: List[str] = []
    daño_total = 0
    for res in resultados:
        if "mensajes_combate" in res:
            mensajes_turno.extend(res["mensajes_combate"])
        if "mensaje" in res and res["mensaje"]:
            mensajes_turno.append(res["mensaje"])
        if "daño" in res:
            daño_total += res["daño"]

    # ── Auto-cambio IA si su Pokémon se debilitó ──
    ai_team = defender_data.get("team", [])
    if ai_team and ai_team[0].get("current_hp", 0) <= 0:
        for i in range(1, len(ai_team)):
            if ai_team[i].get("current_hp", 0) > 0:
                next_poke = ai_team[i].get("name") or ai_team[i].get("nombre")
                if next_poke:
                    defender_data["team"] = orc_cambio_pokemon(
                        player=defender_data, to_pokemon=next_poke
                    )
                    mensajes_turno.append(
                        f"¡El Pokémon de la IA se debilitó! El oponente envió a {next_poke}."
                    )
                break

    # ── Verificación de derrota Humano (Sin auto-cambio) ──
    hu_team = attacker_data.get("team", [])
    if hu_team and hu_team[0].get("current_hp", 0) <= 0:
        hu_todos_ko = all(p.get("current_hp", 0) <= 0 for p in hu_team)
        if hu_todos_ko:
            mensajes_turno.append("¡Todos tus Pokémon se han debilitado!")

    ia_todos_ko = all(p.get("current_hp", 0) <= 0 for p in defender_data.get("team", []))
    hu_todos_ko = all(p.get("current_hp", 0) <= 0 for p in attacker_data.get("team", []))

    # ── Persistir cambios en el estado global ──
    player_obj.set_team(attacker_data["team"])
    defender_obj.set_team(defender_data["team"])

    _update_team_state_for_player(player_name)
    _update_team_state_for_player(target_name)

    await _broadcast_team_state(
        updated_team_label=_PLAYER_TEAM.get(player_name, ""),
        updated_player=player_name,
    )

    # ── Aprendizaje post-batalla: si alguien KO, notificar a la IA evolutiva ──
    if ia_todos_ko or hu_todos_ko:
        try:
            from backend.src.bots.bot3 import learn_from_battle as learn_evo
        except ImportError:
            learn_evo = None

        if learn_evo is not None:
            for nombre_ia, obj_ia in [(player_name, player_obj), (target_name, defender_obj)]:
                if obj_ia.tipo == "IA" and obj_ia.nivel == "DIFICIL":
                    propio_total = sum(p.current_hp for p in obj_ia.team)
                    propio_max = sum(p.stats.get("hp", 1) for p in obj_ia.team)
                    otro = defender_obj if nombre_ia == player_name else player_obj
                    rival_total = sum(p.current_hp for p in otro.team)
                    rival_max = sum(p.stats.get("hp", 1) for p in otro.team)
                    gano = rival_total == 0 and propio_total > 0
                    learn_evo(gano, propio_total, rival_total, propio_max, rival_max)

    resultado_orquestador = {
        "atacante": attacker_data["team"][0],
        "defensor": defender_data["team"][0],
        "daño": daño_total,
        "mensajes": mensajes_turno,
        "ko": ia_todos_ko or hu_todos_ko,
        "turno_interrumpido": False,
        "player_actualizado": attacker_data,
        "target_actualizado": defender_data,
    }

    return {
        "status": "ok",
        "move": f"cambio → {to_pokemon}",
        "player": player_obj.to_dict(),
        "target": defender_obj.to_dict(),
        "resultado_turno": resultado_orquestador,
    }


@app.post("/set/combat_tipe", summary="Enviar tipo de combate al orquestador")
async def set_combat_type(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Define el tipo de combate que debe usar el orquestador.

    Este endpoint solo **informa** al orquestador. No hay difusión por
    WebSocket porque el orquestador procesará esta info a su manera.

    === Payload esperado ===
    ```json
    { "combat_type": "Jugador vs IA" }
    ```
    o también:
    ```json
    { "combat_type": "IA vs IA" }
    ```

    El valor puede venir en cualquiera de estas claves:
    - ``combat_type``
    - ``type``
    - ``tipo``
    """
    combat_type = payload.get("combat_type") or payload.get("type") or payload.get("tipo")
    if not combat_type:
        raise HTTPException(status_code=400, detail="Debe indicar combat_type")

    orc_combat_tipe(
        attacker=payload.get("attacker"),
        defender=payload.get("defender"),
        move=payload.get("move"),
        combat_type=combat_type,
        payload=payload,
    )
    return {"status": "ok", "combat_type": combat_type}


@app.post("/set/ia_level", summary="Enviar nivel de IA al orquestador")
async def set_ia_level(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Configura el nivel de dificultad de la IA.

    === Reglas ===
    - ``FACIL`` → no requiere parámetros adicionales.
    - ``MEDIO`` → ``profundidad`` es obligatorio (por defecto 1 si no se envía).
    - ``DIFICIL`` → los 4 pesos (``peso1``..``peso4``) son **obligatorios**.
      Si falta alguno, el endpoint responde 400 Bad Request.

    === Payloads esperados ===

    FACIL:
    ```json
    { "player": "IA_Oponente", "nivel": "FACIL" }
    ```

    MEDIO:
    ```json
    { "player": "IA_Oponente", "nivel": "MEDIO", "profundidad": 3 }
    ```

    DIFICIL:
    ```json
    {
      "player": "IA_Oponente",
      "nivel": "DIFICIL",
      "peso1": 0.3,
      "peso2": 0.2,
      "peso3": 0.4,
      "peso4": 0.1
    }
    ```

    Después de guardar, persiste en ``PLAYERS``, notifica al orquestador
    via ``orc_ia_level()`` y difunde por ``ws/teams``.
    """
    level = str(payload.get("nivel") or payload.get("level") or "").upper()
    if level not in {"FACIL", "MEDIO", "DIFICIL"}:
        raise HTTPException(status_code=400, detail="nivel debe ser FACIL, MEDIO o DIFICIL")

    profundidad = None
    peso1 = peso2 = peso3 = peso4 = None

    if level == "MEDIO":
        profundidad = payload.get("profundidad", payload.get("depth", 1))
        if profundidad is not None:
            profundidad = int(profundidad)
    elif level == "DIFICIL":
        peso1 = payload.get("peso1")
        peso2 = payload.get("peso2")
        peso3 = payload.get("peso3")
        peso4 = payload.get("peso4")
        if any(p is None for p in [peso1, peso2, peso3, peso4]):
            raise HTTPException(
                status_code=400,
                detail="Para nivel DIFICIL debe enviar los 4 pesos: peso1, peso2, peso3, peso4"
            )
        peso1, peso2, peso3, peso4 = float(peso1), float(peso2), float(peso3), float(peso4)

    player = _build_player_from_payload({
        "player": payload.get("player", "IA"),
        "tipo": "IA",
        "nivel": level,
        "profundidad": profundidad,
        "peso1": peso1,
        "peso2": peso2,
        "peso3": peso3,
        "peso4": peso4,
        **payload,
    })

    # Notificar al orquestador
    orc_ia_level(
        player=player.to_dict(),
        level=level,
        profundidad=profundidad,
        peso1=peso1, peso2=peso2, peso3=peso3, peso4=peso4,
        payload=payload,
    )

    # Notificar al frontend
    await _broadcast_team_state(updated_player=player.name)

    return {
        "status": "ok",
        "level": level,
        "profundidad": profundidad,
        "peso1": peso1,
        "peso2": peso2,
        "peso3": peso3,
        "peso4": peso4,
        "player": player.to_dict(),
    }

@app.post("/set/next_turn_ia", summary="Ejecutar un turno automático de IA vs IA")
async def next_turn_ia(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Procesa un turno completo donde ambos jugadores son bots de IA."""
    player_name = payload.get("player")
    target_name = payload.get("target")

    if not player_name or not target_name:
        raise HTTPException(status_code=400, detail="Debe indicar player y target")

    player_obj = PLAYERS.get(player_name)
    target_obj = PLAYERS.get(target_name)

    if not player_obj or not target_obj:
        raise HTTPException(status_code=404, detail="Jugadores no encontrados")

    attacker_data = player_obj.to_dict()
    defender_data = target_obj.to_dict()

    # 1. Pedir decisiones a ambas IAs
    decision_p1 = orc_decidir_accion_ia(attacker_data, defender_data)
    decision_p2 = orc_decidir_accion_ia(defender_data, attacker_data)

    # 2. Crear las acciones estructuradas
    accion_p1 = orc_crear_accion(attacker_data, decision_p1["tipo"], decision_p1["valor"], defender_data)
    accion_p2 = orc_crear_accion(defender_data, decision_p2["tipo"], decision_p2["valor"], attacker_data)

    # 3. Ejecutar el turno (el orquestador resuelve prioridades y daños)
    resultados = orc_ejecutar_turno(accion_p1, accion_p2)

    mensajes_turno = []
    daño_total = 0
    for res in resultados:
        if "mensajes_combate" in res:
            mensajes_turno.extend(res["mensajes_combate"])
        if "mensaje" in res and res["mensaje"]:
            mensajes_turno.append(res["mensaje"])
        if "daño" in res:
            daño_total += res["daño"]

    # 4. Auto-cambio si la IA 1 muere
    p1_team = attacker_data.get("team", [])
    if p1_team and p1_team[0].get("current_hp", 0) <= 0:
        for i in range(1, len(p1_team)):
            if p1_team[i].get("current_hp", 0) > 0:
                next_poke = p1_team[i].get("name") or p1_team[i].get("nombre")
                if next_poke:
                    attacker_data["team"] = orc_cambio_pokemon(player=attacker_data, to_pokemon=next_poke)
                    mensajes_turno.append(f"¡El Pokémon de {player_name} se debilitó! Envió a {next_poke}.")
                break

    # 5. Auto-cambio si la IA 2 muere
    p2_team = defender_data.get("team", [])
    if p2_team and p2_team[0].get("current_hp", 0) <= 0:
        for i in range(1, len(p2_team)):
            if p2_team[i].get("current_hp", 0) > 0:
                next_poke = p2_team[i].get("name") or p2_team[i].get("nombre")
                if next_poke:
                    defender_data["team"] = orc_cambio_pokemon(player=defender_data, to_pokemon=next_poke)
                    mensajes_turno.append(f"¡El Pokémon de {target_name} se debilitó! Envió a {next_poke}.")
                break

    p1_todos_ko = all(p.get("current_hp", 0) <= 0 for p in attacker_data.get("team", []))
    p2_todos_ko = all(p.get("current_hp", 0) <= 0 for p in defender_data.get("team", []))

    # 6. Guardar estado y notificar por WebSocket
    player_obj.set_team(attacker_data["team"])
    target_obj.set_team(defender_data["team"])

    _update_team_state_for_player(player_name)
    _update_team_state_for_player(target_name)

    await _broadcast_team_state(updated_player=player_name)

    resultado_orquestador = {
        "atacante": attacker_data["team"][0] if attacker_data["team"] else {},
        "defensor": defender_data["team"][0] if defender_data["team"] else {},
        "daño": daño_total,
        "mensajes": mensajes_turno,
        "ko": p1_todos_ko or p2_todos_ko,
        "turno_interrumpido": False,
        "player_actualizado": attacker_data,
        "target_actualizado": defender_data
    }

    return {
        "status": "ok",
        "resultado_turno": resultado_orquestador
    }

@app.websocket("/ws/teams")
async def websocket_teams(websocket: WebSocket) -> None:
    """Canal bidireccional de estado de equipos (WebSocket).

    === Eventos que el frontend puede enviar ===

    **team_update** — Actualizar equipo desde el frontend:
    ```json
    {
      "type": "team_update",
      "team_label": "equipo_1",
      "team": [{"name": "Torterra"}, {"name": "Lucario"}, {"name": "Garchomp"}],
      "player": "Jugador1",
      "tipo": "Humano"
    }
    ```

    **ping** — Mantener conexión viva:
    ```json
    { "type": "ping" }
    ```

    === Eventos que recibe el frontend ===

    El backend difunde el estado completo después de cada cambio via
    ``_broadcast_team_state()``:
    ```json
    {
      "type": "team_state",
      "teams": {
        "equipo_1": [
          { "name": "Torterra", "hp": 100, "max_hp": 100, "types": [...],
            "sprite_url": "...", "activo": true, "moves": [...] },
          ...
        ],
        "equipo_2": [ ... ]
      },
      "players": {
        "Jugador1": { "name": "Jugador1", "tipo": "Humano", "numero": 1,
                      "team_label": "equipo_1", "team": [Pokemon...] },
        "IA_Oponente": { ... }
      }
    }
    ```

    El frontend debe usar este canal para mantenerse sincronizado con el estado
    real del backend después de cada SET endpoint.
    """
    await manager.connect("teams", websocket)
    try:
        await websocket.send_json(
            {
                "type": "status",
                "message": "Conectado al canal de equipos",
            }
        )

        while True:
            payload = await websocket.receive_json()
            event_type = payload.get("type", "team_update")

            if event_type == "team_update":
                team_label = str(payload.get("team_label", "equipo_1"))
                if team_label not in TEAM_STATES:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "detail": "team_label debe ser equipo_1 o equipo_2",
                        }
                    )
                    continue

                team = _normalize_team_payload(payload.get("team", []))
                TEAM_STATES[team_label] = team

                player_name = payload.get("player")
                if player_name:
                    player = _get_or_create_player(player_name, tipo=str(payload.get("tipo", "Humano")))
                    player.numero = int(payload.get("numero", player.numero))
                    player.tipo = str(payload.get("tipo", player.tipo))
                    player.set_team(team)
                    _PLAYER_TEAM[player_name] = team_label

                await _broadcast_team_state(
                    updated_team_label=team_label,
                    updated_player=player_name or "",
                )
            elif event_type == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect("teams", websocket)


@app.websocket("/ws/animations")
async def websocket_animations(websocket: WebSocket) -> None:
    """Canal de animaciones y efectos visuales (WebSocket).

    === Eventos que el frontend puede enviar ===

    **animation_update** — Disparar una animación:
    ```json
    {
      "type": "animation_update",
      "player_name": "Jugador1",
      "player": true,
      "animation": "idle",
      "direction": "front",
      "pokemon_name": "Torterra"
    }

    Si `pokemon_name` existe, el backend busca el Pokémon en el catálogo y
    agrega sus sprites resueltos al mensaje difundido a todos los clientes.
    """
    await manager.connect("animations", websocket)
    try:
        await websocket.send_json(
            {
                "type": "status",
                "message": "Conectado al canal de animaciones",
            }
        )

        while True:
            payload = await websocket.receive_json()
            event_type = payload.get("type", "animation_update")

            if event_type == "animation_update":
                player_name = payload.get("player_name")
                player_flag = bool(payload.get("player", False))

                try:
                    animation_payload = _resolve_animation_payload(payload)
                except HTTPException as exc:
                    await websocket.send_json({"type": "error", "detail": exc.detail})
                    continue

                if player_name:
                    player = _get_or_create_player(player_name, tipo=str(payload.get("tipo", "Humano")))
                    player.set_animation(
                        {
                            "animation": payload.get("animation", "idle"),
                            "player": player_flag,
                            "direction": payload.get("direction", "front"),
                            "sprites": animation_payload.get("sprites", {}),
                        }
                    )

                await manager.broadcast(
                    "animations",
                    {
                        "type": "animation_update",
                        "player": player_flag,
                        "player_name": player_name,
                        "animation": payload.get("animation", "idle"),
                        "direction": payload.get("direction", "front"),
                        "pokemon": animation_payload,
                        "sprites": animation_payload.get("sprites", {}),
                        "message": payload.get("message"),
                    },
                )
            elif event_type == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect("animations", websocket)


# ---------------------------------------------------------------------------
# Página de pruebas temporal para validar los WebSockets de forma visual.
#
# Esta ruta no es parte del contrato principal del backend, pero ayuda a que
# el equipo vea en vivo el comportamiento de /ws/teams y /ws/animations.
# ---------------------------------------------------------------------------
html_ws_test = """
<!DOCTYPE html>
<html>
    <head>
        <title>Prueba de WebSockets PokeFISI</title>
        <style>
            body { font-family: Arial; padding: 20px; display: flex; gap: 20px; }
            .panel { flex: 1; border: 1px solid #ccc; padding: 15px; border-radius: 8px; background: #fdfdfd; }
            ul { background: #eee; padding: 10px; border-radius: 5px; height: 350px; overflow-y: auto; list-style: none; margin-top: 10px; font-family: monospace; font-size: 13px; }
            li { margin-bottom: 8px; border-bottom: 1px solid #ddd; padding-bottom: 5px; word-wrap: break-word; }
            button { padding: 10px 15px; background: #28a745; color: white; border: none; border-radius: 4px; cursor: pointer; }
            button:hover { background: #218838; }
        </style>
    </head>
    <body>
        <div class="panel">
            <h2>⚔️ Canal de Equipos (/ws/teams)</h2>
            <p>Aquí se enviarán los equipos y los mensajes de estado.</p>
            <button onclick="conectarEquipos()">Conectar Equipos</button>
            <ul id="mensajes-equipos"></ul>
        </div>
        <div class="panel">
            <h2>🎬 Canal de Animaciones (/ws/animations)</h2>
            <p>Aquí llegará el booleano 'player', la acción y los sprites.</p>
            <button onclick="conectarAnimaciones()">Conectar Animaciones</button>
            <ul id="mensajes-animaciones"></ul>
        </div>
        <script>
            function conectarEquipos() {
                let ws = new WebSocket("ws://127.0.0.1:8000/ws/teams");
                let lista = document.getElementById('mensajes-equipos');
                ws.onopen = () => lista.innerHTML += "<li>✅ <b>Conectado a Equipos...</b></li>";
                ws.onmessage = (event) => lista.innerHTML += "<li>📩 " + event.data + "</li>";
            }

            function conectarAnimaciones() {
                let ws = new WebSocket("ws://127.0.0.1:8000/ws/animations");
                let lista = document.getElementById('mensajes-animaciones');
                ws.onopen = () => lista.innerHTML += "<li>✅ <b>Conectado a Animaciones...</b></li>";
                ws.onmessage = (event) => lista.innerHTML += "<li>📩 " + event.data + "</li>";
            }
        </script>
    </body>
</html>
"""


@app.get("/tester-ws", summary="Pantalla de prueba dual para WebSockets")
async def tester_websockets() -> HTMLResponse:
    """Muestra una página HTML mínima para probar los dos WebSockets visualmente."""
    return HTMLResponse(html_ws_test)