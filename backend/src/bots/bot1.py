import random
from typing import Any, Dict

from backend.src.player import Player
from backend.src.pokemon import Pokemon
from backend.src.movimiento import Movimiento
from backend.src.bots.utils import player_shallow_view, sync_player_from_dict


def ejecutar_IA_Aleatoria(Player1: Player, Player2: Player) -> Dict[str, Any]:
    """IA aleatoria que elige un índice de movimiento entre 0 y 3.

    Usa vistas superficiales del objeto Player para que las mutaciones del
    orquestador sobre los diccionarios se reflejen en Player1/Player2 en
    memoria. Devuelve la decisión y las vistas usadas.
    """
    p1d = player_shallow_view(Player1)
    p2d = player_shallow_view(Player2)

    equipo = p1d.get("team", []) or []
    if not equipo:
        return {"move_index": None, "reason": "no_active_pokemon"}

    activo = equipo[0]

    # Obtener lista de movimientos (puede ser lista de dicts, strings o instancias)
    moves = []
    if isinstance(activo, dict):
        moves = activo.get("moves", []) or []
    elif isinstance(activo, Pokemon):
        moves = getattr(activo, "moves", []) or []
    else:
        try:
            moves = activo.moves  # type: ignore[attr-defined]
        except Exception:
            moves = []

    if not moves:
        return {"move_index": None, "reason": "no_moves", "player1": p1d}

    # Elegir índice entre 0 y 3 (según especificación)
    select = random.randint(0, 3)
    if select >= len(moves):
        select = select % len(moves)

    chosen_move = moves[select]

    if isinstance(chosen_move, Movimiento):
        move_repr = chosen_move.to_dict()
    elif isinstance(chosen_move, dict):
        move_repr = chosen_move
    else:
        move_repr = {"name": str(chosen_move)}

    # (AQUI VA LA EJECUCION DEL MOVIMIENTO)
    # Implementación mínima: invocar ejecutar_movimiento del orquestador y
    # después sincronizar las vistas al objeto Player en memoria.
    try:
        import importlib
        emod = importlib.import_module('backend.src.orquestador.ejecutar_movimiento')

        # Extraer nombre del movimiento (ejecutar_movimiento espera un string)
        mv = chosen_move
        if isinstance(mv, dict):
            move_name = mv.get('nombre') or mv.get('name') or ''
        elif hasattr(mv, 'nombre'):
            move_name = getattr(mv, 'nombre')
        else:
            move_name = str(mv)

        if move_name:
            # Ejecutar el movimiento; emod.ejecutar_movimiento muta p1d/p2d
            resultado = emod.ejecutar_movimiento(player=p1d, move=move_name, target=p2d)

            # Sincronizar los cambios sobre las vistas al objeto Player real
            try:
                sync_player_from_dict(Player1, p1d)
                sync_player_from_dict(Player2, p2d)
            except Exception:
                # No interruptivo: si el sync falla, el orquestador ya habrá
                # mutado p1d/p2d en memoria; registrar la excepción si es necesario.
                pass

            # Devolver resultado junto con la decisión para que el caller lo procese
            return {
                "player1": p1d,
                "player2": p2d,
                "move_index": int(select),
                "move": move_repr,
                "resultado": resultado,
            }
    except Exception:
        # Si la ejecución falla, caemos al retorno por defecto que incluye la
        # decisión pero sin resultado de orquestador.
        pass

    return {
        "player1": p1d,
        "player2": p2d,
        "move_index": int(select),
        "move": move_repr,
    }


