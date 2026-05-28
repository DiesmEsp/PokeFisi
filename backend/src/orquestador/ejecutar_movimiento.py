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
    ignorar_ia: bool = False,  # <-- FRENO DE RECURSIÓN
    **kwargs: Any,
) -> Dict[str, Any]:
    
    if not player or "team" not in player or not player["team"]:
        raise ValueError("Falta el equipo del jugador atacante.")
    if not target or "team" not in target or not target["team"]:
        raise ValueError("Falta el equipo del jugador defensor.")
    if not move:
        raise ValueError("No se indicó el movimiento a ejecutar.")

    # Si el oponente es IA y no venimos desde un llamado interno de turno.py:
    if not ignorar_ia and target.get("tipo", "").upper() == "IA":
        
        from src.orquestador.ia_router import decidir_accion_ia
        from src.orquestador.turno import crear_accion, ejecutar_turno
        
        accion_humano = crear_accion(player, "ataque", move, target)
        decision_ia = decidir_accion_ia(target, player)
        accion_ia = crear_accion(target, decision_ia["tipo"], decision_ia["valor"], player)
        
        resultados = ejecutar_turno(accion_humano, accion_ia)
        
        mensajes_turno = []
        daño_total = 0
        for res in resultados:
            if "mensajes_combate" in res:
                mensajes_turno.extend(res["mensajes_combate"])
            if "mensaje" in res and res["mensaje"]:
                mensajes_turno.append(res["mensaje"])
            if "daño" in res:
                daño_total += res["daño"]

        # --- Auto-cambio IA ---
        ai_team = target.get("team", [])
        if ai_team and ai_team[0].get("current_hp", 0) <= 0:
            for i in range(1, len(ai_team)):
                if ai_team[i].get("current_hp", 0) > 0:
                    from src.orquestador.cambio_pokemon import cambio_pokemon
                    next_poke = ai_team[i].get("name") or ai_team[i].get("nombre")
                    if next_poke:
                        target["team"] = cambio_pokemon(player=target, to_pokemon=next_poke)
                        mensajes_turno.append(f"¡El Pokémon de la IA se debilitó! El oponente envió a {next_poke}.")
                    break

        # --- Auto-cambio Humano ---
        hu_team = player.get("team", [])
        if hu_team and hu_team[0].get("current_hp", 0) <= 0:
            next_hu = None
            for i in range(1, len(hu_team)):
                if hu_team[i].get("current_hp", 0) > 0:
                    next_hu = hu_team[i].get("name") or hu_team[i].get("nombre")
                    break
            if next_hu:
                from src.orquestador.cambio_pokemon import cambio_pokemon
                player["team"] = cambio_pokemon(player=player, to_pokemon=next_hu)
                mensajes_turno.append(f"¡Tu Pokémon se debilitó! ¡Adelante, {next_hu}!")
            else:
                mensajes_turno.append("¡Todos tus Pokémon se han debilitado!")

        ia_todos_ko = all(p.get("current_hp", 0) <= 0 for p in target.get("team", []))
        hu_todos_ko = all(p.get("current_hp", 0) <= 0 for p in player.get("team", []))

        return {
            "atacante": player["team"][0],
            "defensor": target["team"][0],
            "daño": daño_total,  # <-- Mantenemos el daño para el frontend
            "mensajes": mensajes_turno,
            "ko": ia_todos_ko or hu_todos_ko, # <-- Finaliza si todos mueren
            "turno_interrumpido": False,
            "player_actualizado": player,
            "target_actualizado": target
        }

    # 1. Convertir diccionarios a objetos
    atacante = Pokemon.from_dict(player["team"][0])
    defensor = Pokemon.from_dict(target["team"][0])

    # 2. Obtener el objeto Movimiento completo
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