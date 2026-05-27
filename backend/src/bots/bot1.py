import random
from typing import Any, Dict


def ejecutar_IA_Aleatoria(player1: Dict[str, Any], player2: Dict[str, Any]) -> Dict[str, Any]:
    """IA aleatoria que elige un movimiento al azar del Pokémon activo.

    Recibe diccionarios de jugador (no objetos Player) y devuelve la
    decisión en formato estándar para que el orquestador la ejecute.
    No muta ningún parámetro.
    """
    equipo = player1.get("team", []) or []
    if not equipo:
        return {"tipo": "ataque", "valor": "Placaje"}

    activo = equipo[0]
    moves = activo.get("moves", []) or []

    if not moves:
        return {"tipo": "ataque", "valor": "Placaje"}

    select = random.randint(0, len(moves) - 1)
    chosen = moves[select]

    if isinstance(chosen, dict):
        move_name = chosen.get("nombre") or chosen.get("name", "")
    else:
        move_name = str(chosen)

    return {"tipo": "ataque", "valor": move_name}
