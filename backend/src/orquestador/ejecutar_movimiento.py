"""Ejecución de un movimiento en combate.

Recibe los diccionarios de los jugadores atacante y defensor, y el nombre
del movimiento. Convierte los diccionarios a objetos Pokemon usando los 
métodos oficiales, busca el objeto Movimiento, calcula el daño con la 
fórmula de src.calculos, y devuelve los diccionarios actualizados.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from src.calculos import aplicar_daño_estado, ejecutar_ataque
from src.movimiento import Movimiento
from src.pokemon import Pokemon

# Caché para no leer el JSON de movimientos en cada ataque
_MOVES_DB: Dict[str, Movimiento] = {}


def _get_movimiento(nombre_movimiento: str) -> Movimiento:
    """Busca y retorna el objeto Movimiento desde el JSON."""
    global _MOVES_DB  # noqa: PLW0603
    if not _MOVES_DB:
        # Usamos el método que ya definió tu equipo en movimiento.py
        todos_los_movimientos = Movimiento.load_all_from_json("data/moves.json")
        for m in todos_los_movimientos:
            _MOVES_DB[m.nombre.lower()] = m

    move_lower = nombre_movimiento.lower()
    if move_lower not in _MOVES_DB:
        raise ValueError(f"Movimiento '{nombre_movimiento}' no encontrado en la base de datos.")
    
    return _MOVES_DB[move_lower]


def ejecutar_movimiento(
    player: Optional[Dict[str, Any]] = None,
    move: Optional[str] = None,
    target: Optional[Dict[str, Any]] = None,
    **kwargs: Any,
) -> Dict[str, Any]:
    
    if not player or "team" not in player or not player["team"]:
        raise ValueError("Falta el equipo del jugador atacante.")
    if not target or "team" not in target or not target["team"]:
        raise ValueError("Falta el equipo del jugador defensor.")
    if not move:
        raise ValueError("No se indicó el movimiento a ejecutar.")

    # 1. Convertir diccionarios a objetos
    atacante = Pokemon.from_dict(player["team"][0])
    defensor = Pokemon.from_dict(target["team"][0])

    # 2. Obtener el objeto Movimiento completo (con potencia, tipo, etc.)
    movimiento_obj = _get_movimiento(move)

    mensajes: List[str] = []

    # 3. Verificar si el atacante puede actuar
    if not atacante.esta_consciente():
        return {
            "daño": 0,
            "mensajes": [f"{atacante.name} está debilitado y no puede atacar."],
            "ko": False,
            "turno_interrumpido": True,
            "player_actualizado": player,
            "target_actualizado": target
        }

    # 4. Calcular Daño
    daño, msj_ataque = ejecutar_ataque(atacante, movimiento_obj, defensor)
    mensajes.append(msj_ataque)

    ko = not defensor.esta_consciente()
    if ko:
        mensajes.append(f"¡{defensor.name} se ha debilitado!")

    # 5. Aplicar daño por veneno/quemadura al atacante
    if atacante.esta_consciente():
        daño_estado, msj_estado = aplicar_daño_estado(atacante)
        if msj_estado:
            mensajes.append(msj_estado)
        if not atacante.esta_consciente():
            mensajes.append(f"¡{atacante.name} se ha debilitado por su estado!")

    # 6. Guardar los objetos modificados de vuelta en los diccionarios
    player["team"][0] = atacante.to_dict()
    target["team"][0] = defensor.to_dict()

    return {
        "atacante": player["team"][0],
        "defensor": target["team"][0],
        "daño": daño,
        "mensajes": mensajes,
        "ko": ko,
        "turno_interrumpido": ko,
        "player_actualizado": player,
        "target_actualizado": target
    }