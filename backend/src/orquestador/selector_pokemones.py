"""Selector de Pokémon para construir el equipo del jugador.

Esta función busca los datos en pokemon.json, los pasa por la clase Pokemon
oficial para inicializar HP, habilidades y géneros, y construye el vector de equipo.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.pokemon import Pokemon

_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "pokemon.json"
_POKEMON_RAW_DB: Dict[str, Dict[str, Any]] = {}


def _cargar_pokemon_db() -> Dict[str, Dict[str, Any]]:
    """Carga ``pokemon.json`` en caché como diccionarios crudos."""
    global _POKEMON_RAW_DB
    if _POKEMON_RAW_DB:
        return _POKEMON_RAW_DB

    with open(_DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)

    for pokemon in data.get("pokemons", []):
        nombre = pokemon.get("name", "")
        _POKEMON_RAW_DB[nombre.lower()] = pokemon

    return _POKEMON_RAW_DB



def selector_pokemones(
    player: Optional[Dict[str, Any]] = None,
    team: Optional[List[str]] = None,
    payload: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> List[Dict[str, Any]]:
    """Construye el vector de equipo instanciando la clase Pokemon oficial."""
    if not team:
        raise ValueError("La lista de nombres seleccionados (team) no puede estar vacía.")

    db = _cargar_pokemon_db()
    equipo: List[Dict[str, Any]] = []
    no_encontrados: List[str] = []

    for item in team:
        nombre = item.get("name", "") if isinstance(item, dict) else str(item)
        clave = nombre.strip().lower()
        
        if not clave:
            continue
        pokemon_raw_data = db.get(clave)

        if pokemon_raw_data is None:
            no_encontrados.append(nombre)
            continue

        # 1. Pasamos la data cruda por la clase de Yessli para que inicialice 
        # el current_hp, la habilidad y el género aleatorio.
        poke_obj = Pokemon.from_dict(pokemon_raw_data)
        
        # 2. Lo volvems a convertir a diccionario para guardarlo en la estructura
        poke_dict = poke_obj.to_dict()
        equipo.append(poke_dict)

    if no_encontrados:
        raise ValueError(
            f"Los siguientes Pokémon no fueron encontrados en la base de datos: "
            f"{', '.join(no_encontrados)}"
        )

    # ── Marcar Pokémon activo ──
    for i, pokemon in enumerate(equipo):
        pokemon["activo"] = i == 0

    return equipo