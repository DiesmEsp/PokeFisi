﻿"""API REST y WebSocket para PokeFisi.

Este archivo es el punto de entrada del backend. Aquí están concentrados:
- Los endpoints HTTP que consultan datos de Pokémons, movimientos y habilidades.
- Los endpoints de configuración del orquestador (set/*).
- Los canales WebSocket para compartir equipos y animaciones en tiempo real.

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
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse

from backend.src.movimiento import Movimiento
from backend.src.orquestador import cambio_pokemon as orc_cambio_pokemon
from backend.src.orquestador import combat_tipe as orc_combat_tipe
from backend.src.orquestador import ejecutar_movimiento as orc_ejecutar_movimiento
from backend.src.orquestador import ia_level as orc_ia_level
from backend.src.orquestador import selector_pokemones as orc_selector_pokemones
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

# Carga inicial del catálogo de datos. Estas listas son de solo lectura y se usan
# como fuente de verdad para los endpoints HTTP y para resolver sprites/moves.
POKEMONS: List[Pokemon] = Pokemon.load_all_from_json("data/pokemon.json")
MOVES: List[Movimiento] = Movimiento.load_all_from_json("data/moves.json")

# Estado global del combate. Aquí se guardan los equipos de cada lado del combate.
TEAM_STATES: Dict[str, List[Dict[str, Any]]] = {"equipo_1": [], "equipo_2": []}

# Registro global de jugadores. Se usa para conservar la información del jugador
# entre peticiones HTTP y mensajes WebSocket.
PLAYERS: Dict[str, Player] = {}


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
        )
        PLAYERS[player_name] = player

    player.numero = int(payload.get("numero", payload.get("number", player.numero)))
    player.tipo = str(payload.get("tipo", payload.get("type", player.tipo)))

    if player.tipo == "IA":
        player.nivel = str(payload.get("nivel", payload.get("level", player.nivel or "FACIL"))).upper()
        if player.nivel == "MEDIO":
            player.profundidad = int(payload.get("profundidad", payload.get("depth", player.profundidad or 1)))
        else:
            player.profundidad = None
    else:
        player.nivel = None
        player.profundidad = None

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

    Este endpoint se usa cuando el frontend ya conoce el equipo que va a usar el
    jugador. El backend normaliza la lista, la guarda en TEAM_STATES y la envía
    al stub de selector_pokemones del orquestador.
    """
    team_label = str(payload.get("team_label", "equipo_1"))
    if team_label not in TEAM_STATES:
        raise HTTPException(status_code=400, detail="team_label debe ser equipo_1 o equipo_2")

    raw_team = payload.get("team", [])

    player = _build_player_from_payload(payload)

    # Se llama al orquestador como base para que luego alguien del equipo
    # implemente la lógica real de selección y validación.
    equipo_completo = orc_selector_pokemones(player=player.to_dict(), team=raw_team, payload=payload)
    player.set_team(equipo_completo)
    TEAM_STATES[team_label] = equipo_completo

    return {
        "status": "ok",
        "team_label": team_label,
        "team": equipo_completo,
        "player": player.to_dict(),
    }


@app.post("/set/moves", summary="Enviar un movimiento al orquestador")
async def set_move(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Registra el movimiento que desea ejecutar el jugador."""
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

    return {
        "status": "ok",
        "move": move,
        "player": attacker_data,
        "target": defender_data,
        "resultado_turno": resultado_orquestador
    }


@app.post("/set/changes", summary="Enviar cambio de pokemon al orquestador")
async def set_changes(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Indica qué Pokémon debe convertirse en el activo actual."""
    player_name = payload.get("player")
    to_pokemon = payload.get("to_pokemon") or payload.get("pokemon")
    
    if not player_name or not to_pokemon:
        raise HTTPException(status_code=400, detail="Debe indicar player y to_pokemon")

    # 1. Buscar al jugador REAL en la memoria global (Igual que en set_moves)
    # Asumo que PLAYERS es el diccionario global donde guardan a los jugadores
    player_obj = PLAYERS.get(player_name)
    if not player_obj:
        raise HTTPException(status_code=404, detail=f"Jugador '{player_name}' no existe.")

    player_data = player_obj.to_dict()

    # 2. Llamar a tu orquestador y GUARDAR el vector con las posiciones intercambiadas
    equipo_actualizado = orc_cambio_pokemon(
        player=player_data,
        from_pokemon=payload.get("from_pokemon"),
        to_pokemon=to_pokemon,
        payload=payload,
    )

    # 3. Guardar los cambios en el objeto global
    player_obj.set_team(equipo_actualizado)
    player_obj.set_current_pokemon(str(to_pokemon))

    return {
        "status": "ok",
        "player": player_obj.to_dict(),
        "to_pokemon": to_pokemon,
    }


@app.post("/set/combat_tipe", summary="Enviar tipo de combate al orquestador")
async def set_combat_type(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Define el tipo de combate que debe usar el orquestador.

    El valor puede venir en cualquiera de estas claves:
    - combat_type
    - type
    - tipo

    Es útil para que distintos equipos envíen el mismo dato con nombres
    distintos, sin tener que coordinar el formato exacto.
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

    Valores permitidos:
    - FACIL
    - MEDIO
    - DIFICIL

    Si el nivel es MEDIO y no se manda profundidad, se usa 1 como valor por
    defecto. Esta función también guarda el Player registrado en PLAYERS.
    """
    level = str(payload.get("nivel") or payload.get("level") or "").upper()
    if level not in {"FACIL", "MEDIO", "DIFICIL"}:
        raise HTTPException(status_code=400, detail="nivel debe ser FACIL, MEDIO o DIFICIL")

    profundidad = payload.get("profundidad", payload.get("depth"))
    if level == "MEDIO" and profundidad is None:
        profundidad = 1
    if profundidad is not None:
        profundidad = int(profundidad)

    player = _build_player_from_payload({"player": payload.get("player", "IA"), **payload})
    player.nivel = level
    player.profundidad = profundidad

    orc_ia_level(player=player.to_dict(), level=level, profundidad=profundidad, payload=payload)
    return {
        "status": "ok",
        "level": level,
        "profundidad": profundidad,
        "player": player.to_dict(),
    }


@app.websocket("/ws/teams")
async def websocket_teams(websocket: WebSocket) -> None:
    """Canal para sincronizar equipos y mensajes de estado.

    Eventos esperados:
    - type = "team_update": manda un nuevo equipo
    - type = "ping": comprueba conexión

    Ejemplo de payload:
    {
      "type": "team_update",
      "team_label": "equipo_1",
      "team": [{"name": "Torterra"}, {"name": "Pikachu"}],
      "player": "Jugador1"
    }

    Cuando el evento es válido, el backend difunde el nuevo equipo a todos los
    clientes conectados al canal /ws/teams.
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

                await manager.broadcast(
                    "teams",
                    {
                        "type": "team_update",
                        "team_label": team_label,
                        "team": TEAM_STATES[team_label],
                        "player": player_name,
                        "message": payload.get("message"),
                    },
                )
            elif event_type == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        manager.disconnect("teams", websocket)


@app.websocket("/ws/animations")
async def websocket_animations(websocket: WebSocket) -> None:
    """Canal para sincronizar animaciones, sprites y estado del jugador.

    Eventos esperados:
    - type = "animation_update": envía la animación actual
    - type = "ping": comprueba conexión

    Ejemplo de payload:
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