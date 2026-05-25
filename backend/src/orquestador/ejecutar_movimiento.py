"""Ejecución de un movimiento en combate.

Recibe el Pokémon atacante (posición [0] de su equipo), el movimiento
elegido y el Pokémon defensor (posición [0] del equipo rival).  Delega
el cálculo de daño a ``src.calculos`` y construye un resultado
estructurado que incluye:

- El daño infligido.
- Los mensajes de batalla generados.
- Si el defensor quedó debilitado (KO).
- Si el turno se interrumpe por KO del defensor.
- El estado actualizado de ambos Pokémon.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.calculos import aplicar_daño_estado, ejecutar_ataque
from src.movimiento import Movimiento
from src.pokemon import Pokemon


def ejecutar_movimiento(
    atacante: Pokemon,
    movimiento: Movimiento,
    defensor: Pokemon,
    **kwargs: Any,
) -> Dict[str, Any]:
    """Ejecuta un movimiento y devuelve el resultado completo del turno.

    Parameters
    ----------
    atacante:
        Pokémon que realiza el ataque (posición ``[0]`` de su equipo).
    movimiento:
        Objeto ``Movimiento`` que el atacante quiere usar.
    defensor:
        Pokémon que recibe el ataque (posición ``[0]`` del equipo rival).

    Returns
    -------
    Dict[str, Any]
        Diccionario con la estructura::

            {
                "atacante": { ... estado serializado ... },
                "defensor": { ... estado serializado ... },
                "daño":     int,
                "mensajes": List[str],
                "ko":       bool,       # True si el defensor quedó en 0 HP
                "turno_interrumpido": bool,
            }

        Este diccionario se puede enviar directamente al frontend vía
        ``/ws/teams`` como payload de ``battle_result``.
    """
    mensajes: List[str] = []

    # ── 1. Verificar que el atacante puede actuar ──
    if not atacante.esta_consciente():
        return {
            "atacante": atacante.to_dict(),
            "defensor": defensor.to_dict(),
            "daño": 0,
            "mensajes": [f"{atacante.name} está debilitado y no puede atacar."],
            "ko": False,
            "turno_interrumpido": True,
        }

    # ── 2. Ejecutar el ataque (daño + mensaje de efectividad) ──
    daño, mensaje_ataque = ejecutar_ataque(atacante, movimiento, defensor)
    mensajes.append(mensaje_ataque)

    # ── 3. Verificar KO del defensor ──
    ko = not defensor.esta_consciente()
    turno_interrumpido = ko

    if ko:
        mensajes.append(f"¡{defensor.name} se ha debilitado!")

    # ── 4. Aplicar daño por estado al atacante (quemadura / veneno) ──
    if atacante.esta_consciente():
        daño_estado, mensaje_estado = aplicar_daño_estado(atacante)
        if mensaje_estado:
            mensajes.append(mensaje_estado)
        if not atacante.esta_consciente():
            mensajes.append(f"¡{atacante.name} se ha debilitado por su estado!")

    # ── 5. Construir resultado ──
    return {
        "atacante": atacante.to_dict(),
        "defensor": defensor.to_dict(),
        "daño": daño,
        "mensajes": mensajes,
        "ko": ko,
        "turno_interrumpido": turno_interrumpido,
    }

