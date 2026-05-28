"""Cambio de Pokémon activo dentro del equipo.

Realiza un swap en el vector del equipo: el Pokémon en la posición [0]
(activo) intercambia lugar con el Pokémon que coincida con 'to_pokemon', de
modo que el nuevo activo siempre quede en [0].
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


def cambio_pokemon(
    player: Optional[Dict[str, Any]] = None,
    from_pokemon: Optional[str] = None,
    to_pokemon: Optional[str] = None,
    payload: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> List[Dict[str, Any]]:
    """Intercambia el Pokémon activo (posición 0) con el solicitado.
    Parameters
    ----------
    player:
        Diccionario con los datos del jugador (debe incluir la clave "team").
    from_pokemon:
        Nombre del Pokémon que sale (opcional).
    to_pokemon:
        Nombre del Pokémon que entra a la batalla.
    payload:
        Payload original de la petición.

    Returns
    -------
    List[Dict[str, Any]]
        El mismo vector del equipo con el swap aplicado y las banderas
        ``"activo"`` actualizadas.

    Raises
    ------
    ValueError
        Si falta información, el Pokémon no existe en el equipo, o está debilitado.
    """
    if not player or "team" not in player:
        raise ValueError("No se recibió la información del jugador o su equipo.")
    if not to_pokemon:
        raise ValueError("No se indicó a qué Pokémon se desea cambiar (to_pokemon).")

    equipo: List[Dict[str, Any]] = player.get("team", [])
    if not equipo:
        raise ValueError("El equipo está vacío, no se puede realizar el cambio.")

    # 1. Buscar el índice del Pokémon destino por su nombre
    indice = -1
    for i, p in enumerate(equipo):
        if p.get("name", "").lower() == to_pokemon.lower():
            indice = i
            break

    if indice == -1:
        raise ValueError(
            f"El Pokémon '{to_pokemon}' no se encontró en el equipo del jugador."
        )

    if indice == 0:
        # Ya es el Pokémon activo
        return equipo

    # 2. Validar que el Pokémon destino no esté debilitado
    destino = equipo[indice]
    #hp_actual = destino.get("stats", {}).get("hp", 0)
    hp_actual = destino.get("current_hp", 0) 
    if hp_actual <= 0:
        raise ValueError(
            f"No se puede cambiar a {destino.get('name', '?')}: está debilitado (HP = 0)."
        )

    # 3. Swap entre posición [0] y [indice]
    equipo[0], equipo[indice] = equipo[indice], equipo[0]

    # 4. Actualizar banderas de activo
    for i, pokemon in enumerate(equipo):
        pokemon["activo"] = i == 0

    return equipo