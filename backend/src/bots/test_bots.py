"""Script interactivo de pruebas para los bots.

Este script crea un escenario controlado (dos jugadores con equipos) y permite
ejecutar las funciones públicas esperadas de cada bot que exista en la carpeta
`Backend/src/bots` (por ejemplo `bot2`).

Uso:
    python Backend/src/bots/test_bots.py

El script intentará importar dinámicamente los módulos `Backend.src.bots.bot*`
y ejecutar `generar_arbol` / `ejecutar_IA_heuristica` si existen. También
simula un par de acciones usando `_simular_par_acciones` cuando esté disponible.
"""

from __future__ import annotations

import sys
from pathlib import Path
from pprint import pprint
import importlib
import traceback
from typing import Any, Dict, List, Tuple

# Asegurar que la raíz del proyecto esté en sys.path para imports tipo Backend.src
ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
# También insertar la carpeta 'backend' para que los imports internos que usan
# "src.*" (módulos dentro de backend/src) resuelvan correctamente.
BACKEND_DIR = ROOT / "backend"
if BACKEND_DIR.exists() and str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

try:
    from backend.src.pokemon import Pokemon
    from backend.src.movimiento import Movimiento
    from backend.src.player import Player
    # Importar el módulo ejecutar_movimiento mediante importlib para asegurar
    # que obtenemos el módulo (no la función reexportada).
    emod = importlib.import_module('backend.src.orquestador.ejecutar_movimiento')
    from backend.src.bots.utils import sync_player_from_dict, player_shallow_view
except Exception as e:
    raise SystemExit(f"Error importando modelos del proyecto: {e}\n{traceback.format_exc()}")


def pokemon_dict_with_moves(p: Pokemon) -> Dict[str, Any]:
    d = p.to_dict()
    moves = getattr(p, "moves", None) or []
    d["moves"] = [m.to_dict() for m in moves]
    if "current_hp" not in d:
        d["current_hp"] = getattr(p, "current_hp", d.get("stats", {}).get("hp", 0))
    return d


def build_test_players() -> Tuple[Player, Player]:
    # Movimientos AI
    m_placaje = Movimiento(10, "Placaje", "normal", 40, 100, "fisico")
    m_roca = Movimiento(12, "Roca Afilada", "roca", 80, 95, "fisico")

    p_ai_1 = Pokemon(
        name="Torterra",
        level=50,
        types=["tierra", "planta"],
        stats={"hp": 100, "attack": 80, "defense": 90, "special_attack": 60, "special_defense": 70, "speed": 50},
        abilities=["Overgrow"],
        move_ids=[],
        sprite_files={},
        state=None,
        current_hp=100,
    )
    p_ai_1.moves = [m_placaje, m_roca]

    p_ai_2 = Pokemon(
        name="Pikachu",
        level=50,
        types=["electrico"],
        stats={"hp": 80, "attack": 55, "defense": 40, "special_attack": 50, "special_defense": 50, "speed": 90},
        abilities=["Static"],
        move_ids=[],
        sprite_files={},
        state=None,
        current_hp=80,
    )
    p_ai_2.moves = [Movimiento(11, "Impactrueno", "electrico", 40, 100, "fisico")]

    # Movimientos Humano / Oponente
    p_h_1 = Pokemon(
        name="Magikarp",
        level=50,
        types=["agua"],
        stats={"hp": 50, "attack": 10, "defense": 55, "special_attack": 20, "special_defense": 20, "speed": 80},
        abilities=["Swift Swim"],
        move_ids=[],
        sprite_files={},
        state=None,
        current_hp=50,
    )
    p_h_1.moves = [Movimiento(13, "Salpicadura", "agua", 0, 0, "estado")]

    p_h_2 = Pokemon(
        name="Gyarados",
        level=50,
        types=["agua", "volador"],
        stats={"hp": 120, "attack": 125, "defense": 79, "special_attack": 60, "special_defense": 100, "speed": 81},
        abilities=["Intimidate"],
        move_ids=[],
        sprite_files={},
        state=None,
        current_hp=120,
    )
    p_h_2.moves = [Movimiento(14, "Hidrobomba", "agua", 110, 80, "fisico")]

    # Registrar movimientos en la DB local del orquestador para que ejecutar_movimiento
    # los encuentre por nombre durante la simulación. Esto facilita las pruebas
    # en un entorno controlado sin necesidad de leer data/moves.json.
    try:
        for mv in (p_ai_1.moves + p_ai_2.moves + p_h_1.moves + p_h_2.moves):
            emod._MOVES_DB[mv.nombre.lower()] = mv
    except Exception:
        # Si no tenemos acceso al módulo interno, no es crítico; la simulación
        # puede fallar y el script lo informará.
        pass

    # Normalizar equipos como dicts completos
    team_ai = [pokemon_dict_with_moves(p_ai_1), pokemon_dict_with_moves(p_ai_2)]
    team_h = [pokemon_dict_with_moves(p_h_1), pokemon_dict_with_moves(p_h_2)]

    # El constructor Player ya deriva el pokemon activo de la posición 0 del team
    player_ai = Player(name="AI", number=1, tipo="IA", nivel="MEDIO", profundidad=2, team=team_ai)
    player_h = Player(name="Human", number=2, tipo="Humano", team=team_h)

    return player_ai, player_h


def discover_bot_modules() -> List[str]:
    bots_dir = Path(__file__).resolve().parent
    mods: List[str] = []
    for p in bots_dir.glob("bot*.py"):
        if p.name == Path(__file__).name:
            continue
        if p.name == "__init__.py":
            continue
        mods.append(p.stem)
    return sorted(mods)


def import_bot_module(mod_name: str):
    full_name = f"backend.src.bots.{mod_name}"
    try:
        return importlib.import_module(full_name)
    except Exception:
        print(f"Error importando {full_name}:\n", traceback.format_exc())
        return None


def run_bot_tests(bot_module, player_ai: Player, player_h: Player):
    print("\n--- Ejecutando pruebas para:", getattr(bot_module, "__name__", str(bot_module)))
    try:
        # generar_arbol
        if hasattr(bot_module, "generar_arbol"):
            print("generar_arbol ->")
            root = bot_module.generar_arbol(player_ai, player_h)
            pprint(root)
        else:
            print("generar_arbol no está disponible en este bot")

        # acciones posibles
        if hasattr(bot_module, "_acciones_posibles"):
            print("\nAcciones posibles (IA):")
            pprint(bot_module._acciones_posibles(player_ai))
            print("Acciones posibles (Oponente):")
            pprint(bot_module._acciones_posibles(player_h))

        # ejecutar_IA_heuristica
        res = None
        if hasattr(bot_module, "ejecutar_IA_heuristica"):
            print("\nEjecutar IA heurística ->")
            res = bot_module.ejecutar_IA_heuristica(player_ai, player_h)
            pprint(res)
        else:
            print("ejecutar_IA_heuristica no está disponible en este bot")

        # Simular un par de acciones si la función está expuesta
        action = None
        if isinstance(res, dict):
            action = res.get("action")
        if not action and hasattr(bot_module, "_acciones_posibles"):
            acts = bot_module._acciones_posibles(player_ai)
            if acts:
                action = acts[0]

        op_actions = []
        if hasattr(bot_module, "_acciones_posibles"):
            op_actions = bot_module._acciones_posibles(player_h)

        op_action = op_actions[0] if op_actions else {"tipo": "ataque", "move": ""}

        # Preferimos ejecutar una acción real usando la vista superficial y
        # luego sincronizar los cambios al objeto Player real para que las
        # mutaciones (por ejemplo pérdida de HP) persistan.
        if hasattr(bot_module, 'ejecutar_IA_Aleatoria'):
            try:
                # Ejecutar la IA aleatoria (debe devolver player1, player2 vistas y move)
                decision = bot_module.ejecutar_IA_Aleatoria(player_ai, player_h)
                pprint(decision)

                p1d = decision.get('player1') or player_shallow_view(player_ai)
                p2d = decision.get('player2') or player_shallow_view(player_h)
                move = decision.get('move') or {}

                # Extraer nombre del movimiento de forma robusta
                if isinstance(move, dict):
                    move_name = move.get('nombre') or move.get('name') or ''
                else:
                    move_name = str(move)

                if move_name:
                    print(f"Ejecutando movimiento elegido: {move_name}")
                    try:
                        res_move = emod.ejecutar_movimiento(player=p1d, move=move_name, target=p2d)
                        print("Resultado ejecutar_movimiento:")
                        pprint(res_move)
                    except Exception as e:
                        print("Error ejecutando movimiento:", e)

                    # Sincronizar los cambios hechos sobre las vistas al objeto Player
                    try:
                        sync_player_from_dict(player_ai, p1d)
                        sync_player_from_dict(player_h, p2d)
                    except Exception:
                        print("Advertencia: sync_player_from_dict falló", traceback.format_exc())

                    print("Estado Player AI después de ejecutar y sync:")
                    pprint(player_ai.to_dict())
                    print("Estado Player Humano después de ejecutar y sync:")
                    pprint(player_h.to_dict())
                else:
                    print("Movimiento no identificado, no se ejecutará.")
            except Exception:
                print("Error al ejecutar IA aleatoria:\n", traceback.format_exc())

        elif action and hasattr(bot_module, "_simular_par_acciones"):
            print("\nSimulando par de acciones:")
            p1d = player_ai
            p2d = player_h
            new_p1, new_p2, term = bot_module._simular_par_acciones(p1d, action, p2d, op_action)
            print("Terminal?", term)
            print("Player AI después del turno:")
            pprint(new_p1)
            print("Player Oponente después del turno:")
            pprint(new_p2)
        else:
            print("No hay acción para simular o _simular_par_acciones no está disponible.")

    except Exception:
        print("Error durante la ejecución de pruebas:\n", traceback.format_exc())


def main():
    player_ai, player_h = build_test_players()

    mods = discover_bot_modules()
    if not mods:
        print("No se encontraron módulos de bot en la carpeta.")
        return

    print("Bots detectados:")
    for i, m in enumerate(mods, 1):
        print(f"  {i}. {m}")

    choice = input('\nEjecutar pruebas para (número) o A para todos [A]: ').strip()
    if not choice or choice.lower() == 'a':
        to_run = mods
    else:
        try:
            idx = int(choice) - 1
            to_run = [mods[idx]]
        except Exception:
            print("Selección inválida. Saliendo.")
            return

    for mod in to_run:
        mod_obj = import_bot_module(mod)
        if mod_obj:
            run_bot_tests(mod_obj, player_ai, player_h)


if __name__ == '__main__':
    main()
