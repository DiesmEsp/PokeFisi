"""Selector de Pokémon para construir el equipo del jugador.

Este módulo construye el vector de equipo completo que luego se almacena
en ``Player.team`` y viaja por los WebSockets.

=== Flujo ===
1. Recibe la lista de nombres del frontend (humano) o la genera aleatoriamente (IA).
2. Para cada Pokémon: instancia ``Pokemon``, selecciona **4 movimientos
   aleatorios de los 6 disponibles**, resuelve los objetos ``Movimiento``.
3. Marca el primer Pokémon como activo (``activo = True`` en posición 0).
4. Devuelve ``List[Dict]`` serializada para que ``api.py`` la almacene en
   ``Player.set_team()`` y la difunda por ``ws/teams``.

=== Reglas ===
- **Jugador Humano**: el frontend envía los nombres vía ``/set/vector_pokemon``.
- **Jugador IA**: si no se pasa ``team``, se eligen 4 Pokémon **al azar** del
  catálogo completo (``pokemon.json``).
- **Movimientos**: siempre se seleccionan 4 al azar de los ``move_ids``
  disponibles de cada Pokémon. No hay selección manual.
"""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.movimiento import Movimiento
from src.pokemon import Pokemon

_DATA_PATH_POKEMON = Path(__file__).resolve().parents[2] / "data" / "pokemon.json"
_DATA_PATH_MOVES = Path(__file__).resolve().parents[2] / "data" / "moves.json"

_POKEMON_RAW_DB: Dict[str, Dict[str, Any]] = {}
_MOVES_DB: Dict[int, Movimiento] = {}


def _cargar_pokemon_db() -> Dict[str, Dict[str, Any]]:
    global _POKEMON_RAW_DB
    if not _POKEMON_RAW_DB:
        with open(_DATA_PATH_POKEMON, encoding="utf-8") as f:
            data = json.load(f)
        for pokemon in data.get("pokemons", []):
            _POKEMON_RAW_DB[pokemon["name"].lower()] = pokemon
    return _POKEMON_RAW_DB


def _cargar_moves_db() -> Dict[int, Movimiento]:
    global _MOVES_DB
    if not _MOVES_DB:
        todos = Movimiento.load_all_from_json(str(_DATA_PATH_MOVES))
        _MOVES_DB = {m.id: m for m in todos}
    return _MOVES_DB


def _elegir_4_movimientos(move_ids: List[int], movimientos: Dict[int, Movimiento]) -> List[Movimiento]:
    """Selecciona 4 movimientos aleatorios de la lista disponible.

    Regla: cada Pokémon puede tener hasta 6 movimientos en ``move_ids``,
    pero en batalla solo puede usar 4. La selección es **totalmente aleatoria**
    para garantizar que no haya ventaja en la elección, ni para el jugador
    humano ni para la IA.

    Si el Pokémon tiene 4 o menos movimientos disponibles, se usan todos.
    """
    disponibles = [mid for mid in move_ids if mid in movimientos]
    if len(disponibles) <= 4:
        seleccionados = disponibles
    else:
        seleccionados = random.sample(disponibles, 4)
    return [movimientos[mid] for mid in seleccionados]


def selector_pokemones(
    player: Optional[Dict[str, Any]] = None,
    team: Optional[List[str]] = None,
    payload: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> List[Dict[str, Any]]:
    """Construye el vector de equipo.

    Parameters
    ----------
    player:
        Diccionario del jugador (debe incluir ``"tipo"``).
    team:
        Lista de nombres de Pokémon seleccionados por el jugador humano.
        Si no se pasa y el jugador es IA, se eligen 4 al azar del catálogo.
    payload:
        Payload original de la petición.

    Returns
    -------
    List[Dict[str, Any]]
        Vector de Pokémon serializados, cada uno con 4 movimientos resueltos
        y la bandera ``activo``.
    """
    db = _cargar_pokemon_db()
    movimientos = _cargar_moves_db()
    equipo: List[Dict[str, Any]] = []

    jugador = player or {}
    tipo_jugador = jugador.get("tipo", "Humano")

    # ── Determinar lista de nombres ──
    nombres: List[str] = []

    if team:
        # Equipo proporcionado por el frontend
        for item in team:
            if isinstance(item, dict):
                nombre = item.get("name", "")
            else:
                nombre = str(item)
            if nombre.strip():
                nombres.append(nombre.strip())
    elif tipo_jugador == "IA":
        # Selección aleatoria para IA
        todas_las_claves = list(db.keys())
        if len(todas_las_claves) <= 4:
            seleccion = todas_las_claves
        else:
            seleccion = random.sample(todas_las_claves, 4)
        nombres = [db[clave]["name"] for clave in seleccion]
    else:
        raise ValueError(
            "Debe proporcionar un 'team' para jugadores humanos."
        )

    # ── Construir cada Pokémon ──
    no_encontrados: List[str] = []

    for nombre in nombres:
        clave = nombre.strip().lower()
        pokemon_raw_data = db.get(clave)

        if pokemon_raw_data is None:
            no_encontrados.append(nombre)
            continue

        # Instanciar objeto Pokemon
        poke_obj = Pokemon.from_dict(pokemon_raw_data)

        # Seleccionar 4 movimientos aleatorios y resolverlos
        movs = _elegir_4_movimientos(poke_obj.move_ids, movimientos)
        poke_obj.moves = movs

        poke_dict = poke_obj.to_dict()
        poke_dict["moves"] = [m.to_dict() for m in movs]
        equipo.append(poke_dict)

    if no_encontrados:
        raise ValueError(
            f"Los siguientes Pokémon no fueron encontrados en la base de datos: "
            f"{', '.join(no_encontrados)}"
        )

    if not equipo:
        raise ValueError("No se pudo construir ningún Pokémon para el equipo.")

    # ── Marcar Pokémon activo ──
    for i, pokemon in enumerate(equipo):
        pokemon["activo"] = i == 0

    return equipo
