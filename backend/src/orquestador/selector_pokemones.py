"""Selector de Pokémon para construir el equipo del jugador.

Esta función es el punto central para:
- buscar los datos completos de cada Pokémon seleccionado en pokemon.json,
- construir el vector de equipo (lista de diccionarios),
- marcar al Pokémon en la posición [0] como el activo en combate,
- validar que cada nombre exista en la base de datos.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

# ──────────────────────────────────────────────
# Carga del JSON (una sola vez al importar)
# ──────────────────────────────────────────────

_DATA_PATH = Path(__file__).resolve().parents[2] / "data" / "pokemon.json"

_POKEMON_DB: Dict[str, Dict[str, Any]] = {}


def _cargar_pokemon_db() -> Dict[str, Dict[str, Any]]:
    """Carga ``pokemon.json`` y devuelve un dict indexado por nombre (minúsculas).

    Se cachea en ``_POKEMON_DB`` para evitar lecturas repetidas del disco.
    """
    global _POKEMON_DB  # noqa: PLW0603
    if _POKEMON_DB:
        return _POKEMON_DB

    with open(_DATA_PATH, encoding="utf-8") as f:
        data = json.load(f)

    for pokemon in data.get("pokemons", []):
        nombre = pokemon.get("name", "")
        _POKEMON_DB[nombre.lower()] = pokemon

    return _POKEMON_DB


# ──────────────────────────────────────────────
# Función principal
# ──────────────────────────────────────────────


def selector_pokemones(
    nombres_seleccionados: List[str],
    **kwargs: Any,
) -> List[Dict[str, Any]]:
    """Construye el vector de equipo a partir de una lista de nombres.

    Parameters
    ----------
    nombres_seleccionados:
        Lista de strings con los nombres de los Pokémon elegidos.
        Ejemplo: ``["Torterra", "Pikachu"]``.

    Returns
    -------
    List[Dict[str, Any]]
        Lista de diccionarios con los datos completos de cada Pokémon.
        El elemento en la posición ``[0]`` se marca con ``"activo": True``
        y será considerado el Pokémon activo en combate; el resto tendrá
        ``"activo": False``.

    Raises
    ------
    ValueError
        Si ``nombres_seleccionados`` está vacía o si algún nombre no se
        encuentra en ``pokemon.json``.
    """
    if not nombres_seleccionados:
        raise ValueError("La lista de nombres seleccionados no puede estar vacía.")

    db = _cargar_pokemon_db()
    equipo: List[Dict[str, Any]] = []
    no_encontrados: List[str] = []

    for nombre in nombres_seleccionados:
        clave = nombre.strip().lower()
        pokemon_data = db.get(clave)

        if pokemon_data is None:
            no_encontrados.append(nombre)
            continue

        # deep-copy para no mutar la caché compartida
        equipo.append(copy.deepcopy(pokemon_data))

    # ── Manejo de errores ──
    if no_encontrados:
        raise ValueError(
            f"Los siguientes Pokémon no fueron encontrados en la base de datos: "
            f"{', '.join(no_encontrados)}"
        )

    # ── Marcar Pokémon activo ──
    for i, pokemon in enumerate(equipo):
        pokemon["activo"] = i == 0

    return equipo
