"""Cambio de Pokémon activo dentro del equipo.

Realiza un swap en el vector del equipo: el Pokémon en la posición [0]
(activo) intercambia lugar con el Pokémon en el índice seleccionado, de
modo que el nuevo activo siempre quede en [0].
"""

from __future__ import annotations

from typing import Any, Dict, List


def cambio_pokemon(
    equipo: List[Dict[str, Any]],
    indice: int,
    **kwargs: Any,
) -> List[Dict[str, Any]]:
    """Intercambia el Pokémon activo (posición 0) con el del índice dado.

    Parameters
    ----------
    equipo:
        Vector del equipo (lista de dicts). La posición ``[0]`` es el
        Pokémon activo en combate.
    indice:
        Índice del Pokémon que debe pasar a ser el activo.

    Returns
    -------
    List[Dict[str, Any]]
        El mismo vector ``equipo`` con el swap aplicado y las banderas
        ``"activo"`` actualizadas.

    Raises
    ------
    ValueError
        Si el equipo está vacío, el índice está fuera de rango, o el
        Pokémon en el índice destino está debilitado (hp <= 0).
    """
    if not equipo:
        raise ValueError("El equipo está vacío, no se puede realizar el cambio.")

    if indice < 0 or indice >= len(equipo):
        raise ValueError(
            f"Índice {indice} fuera de rango. El equipo tiene {len(equipo)} Pokémon "
            f"(índices válidos: 0 – {len(equipo) - 1})."
        )

    if indice == 0:
        # Ya es el Pokémon activo, no hay nada que hacer.
        return equipo

    # Validar que el Pokémon destino no esté debilitado
    destino = equipo[indice]
    hp_actual = destino.get("stats", {}).get("hp", 0)
    if hp_actual <= 0:
        raise ValueError(
            f"No se puede cambiar a {destino.get('name', '?')}: está debilitado (HP = 0)."
        )

    # Swap entre posición [0] y [indice]
    equipo[0], equipo[indice] = equipo[indice], equipo[0]

    # Actualizar banderas de activo
    for i, pokemon in enumerate(equipo):
        pokemon["activo"] = i == 0

    return equipo
