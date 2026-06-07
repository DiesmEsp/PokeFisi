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
        print(f"[Bot1] ⚠️ FALLBACK: player1 no tiene equipo. Keys: {list(player1.keys())}")
        return {"tipo": "ataque", "valor": "Terremoto"}

    activo = equipo[0]
    moves = activo.get("moves", []) or []

    if not moves:
        print(f"[Bot1] ⚠️ FALLBACK: Pokémon activo sin moves. Activo keys: {list(activo.keys()) if isinstance(activo, dict) else type(activo)}")
        return {"tipo": "ataque", "valor": "Terremoto"}

    select = random.randint(0, len(moves) - 1)
    chosen = moves[select]

    if isinstance(chosen, dict):
        move_name = chosen.get("nombre") or chosen.get("name", "")
    else:
        move_name = str(chosen)

    if not move_name:
        print(f"[Bot1] ⚠️ move_name vacío. chosen={chosen}")

    print(f"[Bot1] Decisión: ataque con '{move_name}' (index={select})")
    return {"tipo": "ataque", "valor": move_name}
