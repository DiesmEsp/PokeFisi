"""Función base para el tipo de combate.

Este archivo permite separar la lógica de configuración del combate de la
lógica de los endpoints HTTP. La idea es que el frontend o el equipo de
orquestación envíe el tipo de combate y aquí se prepare el valor para que otra
parte del sistema lo use.

Ejemplos de `combat_type` que podrían usarse:
- "normal"
- "doble"
- "especial"
- "simulacion"

Actualmente solo existe la firma para que la API pueda llamarla sin ruptura.
"""


def combat_tipe(attacker=None, defender=None, move=None, **kwargs):
    """Stub base para definir el tipo de combate.

    El equipo puede ampliar esta función para que valide quién ataca, quién
    defiende y qué movimiento se está usando.
    """
    pass
