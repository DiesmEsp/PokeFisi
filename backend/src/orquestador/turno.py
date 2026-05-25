"""Controlador de turno del combate.

Define la lógica de prioridad para resolver el orden de ejecución en cada
turno del combate:

1. Cambio de Pokémon → prioridad máxima (se ejecuta primero).
2. Ataque vs ataque   → ataca primero el de mayor ``speed``.
3. Empate en speed    → decisión aleatoria con ``random.choice``.
"""

from __future__ import annotations

import random
from typing import Any, Callable, Dict, List, Literal, Tuple

# Tipos de acción que un jugador puede elegir en su turno
ACCION_CAMBIO = "cambio"
ACCION_ATAQUE = "ataque"

# Prioridades numéricas (menor = se ejecuta primero)
_PRIORIDAD = {
    ACCION_CAMBIO: 1,
    ACCION_ATAQUE: 2,
}


# ────────────────────────────────────────────
# Estructura de una acción de turno
# ────────────────────────────────────────────

def crear_accion(
    jugador: str,
    tipo: str,
    equipo: List[Dict[str, Any]],
    *,
    indice_cambio: int | None = None,
    movimiento_id: int | None = None,
) -> Dict[str, Any]:
    """Construye un diccionario de acción para un turno.

    Parameters
    ----------
    jugador:
        Identificador del jugador (ej. ``"jugador1"``).
    tipo:
        ``"cambio"`` o ``"ataque"``.
    equipo:
        Vector del equipo del jugador.
    indice_cambio:
        Índice del Pokémon al que se quiere cambiar (solo si tipo es cambio).
    movimiento_id:
        ID del movimiento a ejecutar (solo si tipo es ataque).
    """
    if tipo not in _PRIORIDAD:
        raise ValueError(f"Tipo de acción inválido: {tipo!r}. Usa '{ACCION_CAMBIO}' o '{ACCION_ATAQUE}'.")

    return {
        "jugador": jugador,
        "tipo": tipo,
        "equipo": equipo,
        "indice_cambio": indice_cambio,
        "movimiento_id": movimiento_id,
        "prioridad": _PRIORIDAD[tipo],
    }


# ────────────────────────────────────────────
# Resolver orden de ejecución
# ────────────────────────────────────────────

def _speed_activo(equipo: List[Dict[str, Any]]) -> int:
    """Devuelve el stat ``speed`` del Pokémon activo (posición [0])."""
    if not equipo:
        return 0
    return equipo[0].get("stats", {}).get("speed", 0)


def resolver_orden(
    accion_j1: Dict[str, Any],
    accion_j2: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Determina quién actúa primero en el turno.

    Reglas de prioridad:
    1. Si una acción es un **cambio** y la otra un **ataque**, el cambio
       va primero (prioridad 1 < prioridad 2).
    2. Si **ambas** son del mismo tipo, se compara el ``speed`` del Pokémon
       activo (posición [0]) de cada equipo.
    3. Si hay **empate en speed**, se decide al azar con ``random.choice``.

    Parameters
    ----------
    accion_j1:
        Diccionario de acción del jugador 1 (creado con ``crear_accion``).
    accion_j2:
        Diccionario de acción del jugador 2.

    Returns
    -------
    Tuple[Dict, Dict]
        ``(primero, segundo)`` — la acción que se ejecuta primero y la que
        se ejecuta después.
    """
    p1 = accion_j1["prioridad"]
    p2 = accion_j2["prioridad"]

    # Caso 1: prioridades diferentes (cambio vs ataque)
    if p1 != p2:
        return (accion_j1, accion_j2) if p1 < p2 else (accion_j2, accion_j1)

    # Caso 2: misma prioridad → comparar speed del Pokémon activo
    speed_j1 = _speed_activo(accion_j1["equipo"])
    speed_j2 = _speed_activo(accion_j2["equipo"])

    if speed_j1 > speed_j2:
        return (accion_j1, accion_j2)
    if speed_j2 > speed_j1:
        return (accion_j2, accion_j1)

    # Caso 3: empate en speed → decisión aleatoria
    orden = random.choice([(accion_j1, accion_j2), (accion_j2, accion_j1)])
    return orden


# ────────────────────────────────────────────
# Bucle principal del turno
# ────────────────────────────────────────────

def ejecutar_turno(
    accion_j1: Dict[str, Any],
    accion_j2: Dict[str, Any],
    *,
    callback_cambio: Callable[..., Any] | None = None,
    callback_ataque: Callable[..., Any] | None = None,
) -> List[Dict[str, Any]]:
    """Bucle principal de un turno de combate.

    Resuelve el orden de ejecución y aplica las acciones secuencialmente.

    Parameters
    ----------
    accion_j1, accion_j2:
        Acciones de cada jugador (creadas con ``crear_accion``).
    callback_cambio:
        Función que se invoca cuando la acción es un cambio.
        Firma esperada: ``callback_cambio(equipo, indice) -> equipo``.
    callback_ataque:
        Función que se invoca cuando la acción es un ataque.
        Firma esperada: ``callback_ataque(equipo_atacante, equipo_defensor, movimiento_id) -> resultado``.

    Returns
    -------
    List[Dict[str, Any]]
        Lista con los resultados de cada acción ejecutada, en orden.
    """
    primero, segundo = resolver_orden(accion_j1, accion_j2)
    resultados: List[Dict[str, Any]] = []

    for accion in (primero, segundo):
        resultado: Dict[str, Any] = {
            "jugador": accion["jugador"],
            "tipo": accion["tipo"],
            "ejecutado": False,
        }

        if accion["tipo"] == ACCION_CAMBIO and callback_cambio is not None:
            callback_cambio(accion["equipo"], accion["indice_cambio"])
            resultado["ejecutado"] = True

        elif accion["tipo"] == ACCION_ATAQUE and callback_ataque is not None:
            # Determinar cuál es el equipo oponente
            equipo_oponente = (
                accion_j2["equipo"] if accion is accion_j1
                else accion_j1["equipo"]
            )
            callback_ataque(accion["equipo"], equipo_oponente, accion["movimiento_id"])
            resultado["ejecutado"] = True

        resultados.append(resultado)

    return resultados
