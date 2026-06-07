"""Controlador de turno del combate.

Define la lógica de prioridad para resolver el orden de ejecución en cada
turno del combate y ejecuta las acciones usando los módulos del orquestador.
"""

from __future__ import annotations

import random
from typing import Any, Dict, List, Tuple

# Importamos las funciones que ya construiste
from .cambio_pokemon import cambio_pokemon
from .ejecutar_movimiento import ejecutar_movimiento

from src.calculos import aplicar_daño_estado
from src.pokemon import Pokemon

ACCION_CAMBIO = "cambio"
ACCION_ATAQUE = "ataque"

_PRIORIDAD = {
    ACCION_CAMBIO: 1,
    ACCION_ATAQUE: 2,
}

def crear_accion(
    player_dict: Dict[str, Any],
    tipo: str,
    valor_accion: str,
    target_dict: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Construye el diccionario de acción para un turno.

    Parameters
    ----------
    player_dict:
        Diccionario completo del jugador que hace la acción.
    tipo:
        "cambio" o "ataque".
    valor_accion:
        Nombre del Pokémon al que se cambia, o nombre del movimiento a usar.
    target_dict:
        Diccionario del jugador defensor (solo necesario si tipo == "ataque").
    """
    if tipo not in _PRIORIDAD:
        raise ValueError(f"Tipo inválido: {tipo}. Usa '{ACCION_CAMBIO}' o '{ACCION_ATAQUE}'.")

    return {
        "player": player_dict,
        "target": target_dict,
        "tipo": tipo,
        "valor": valor_accion,
        "prioridad": _PRIORIDAD[tipo],
    }

def _speed_activo(player_dict: Dict[str, Any]) -> int:
    """Devuelve el stat ``speed`` del Pokémon activo (posición [0])."""
    equipo = player_dict.get("team", [])
    if not equipo:
        return 0
    return equipo[0].get("stats", {}).get("speed", 0)

def resolver_orden(
    accion_j1: Dict[str, Any],
    accion_j2: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Determina quién actúa primero según prioridad y velocidad."""
    p1 = accion_j1["prioridad"]
    p2 = accion_j2["prioridad"]

    # 1. Prioridad: Cambio > Ataque
    if p1 != p2:
        return (accion_j1, accion_j2) if p1 < p2 else (accion_j2, accion_j1)

    # 2. Misma prioridad: Comparar Speed
    speed_j1 = _speed_activo(accion_j1["player"])
    speed_j2 = _speed_activo(accion_j2["player"])

    if speed_j1 > speed_j2:
        return (accion_j1, accion_j2)
    if speed_j2 > speed_j1:
        return (accion_j2, accion_j1)

    # 3. Empate en Speed: Aleatorio
    return random.choice([(accion_j1, accion_j2), (accion_j2, accion_j1)])


def ejecutar_turno(accion_j1: Dict[str, Any], accion_j2: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Bucle principal de un turno de combate.

    Resuelve el orden, ejecuta las acciones secuencialmente y detiene el 
    turno si un Pokémon es debilitado (KO).
    """
    primero, segundo = resolver_orden(accion_j1, accion_j2)
    resultados = []
    turno_interrumpido = False

    for accion in (primero, segundo):
        # Regla de oro: Si el primero mató al segundo, y el segundo iba a atacar, se cancela.
        # (Si el segundo iba a cambiar, hubiera tenido prioridad 1 y atacado primero, 
        # así que si llega a este punto con turno interrumpido, siempre es un ataque frustrado).
        if turno_interrumpido and accion["tipo"] == ACCION_ATAQUE:
            resultados.append({
                "jugador": accion["player"].get("name", "Desconocido"),
                "tipo": accion["tipo"],
                "ejecutado": False,
                "mensaje": f"El turno de {accion['player'].get('name')} fue cancelado porque su Pokémon se debilitó."
            })
            continue

        if accion["tipo"] == ACCION_CAMBIO:
            # Ejecuta tu módulo de cambio
            nuevo_equipo = cambio_pokemon(
                player=accion["player"],
                to_pokemon=accion["valor"]
            )
            accion["player"]["team"] = nuevo_equipo
            resultados.append({
                "jugador": accion["player"].get("name"),
                "tipo": "cambio",
                "ejecutado": True,
                "mensaje": f"{accion['player'].get('name')} cambió a {accion['valor']}."
            })

        elif accion["tipo"] == ACCION_ATAQUE:
            # Ejecuta tu módulo de ataque (daño, stats, estados)
            res_ataque = ejecutar_movimiento(
                player=accion["player"],
                move=accion["valor"],
                target=accion["target"],
                ignorar_ia=True
            )
            
            # Verificamos si el ataque mató al rival para cancelar la siguiente acción
            if res_ataque.get("ko", False):
                turno_interrumpido = True

            resultados.append({
                "jugador": accion["player"].get("name"),
                "tipo": "ataque",
                "ejecutado": True,
                "mensajes_combate": res_ataque["mensajes"],
                "daño": res_ataque["daño"]
            })

    # ── Fase final: Daño residual por estados (veneno/quemadura) ──
    # Se aplica al cierre del turno a AMBOS Pokémon activos que sigan vivos.
    for accion in (primero, segundo):
        equipo = accion["player"].get("team", [])
        if not equipo:
            continue
        poke_dict = equipo[0]
        if poke_dict.get("current_hp", 0) <= 0:
            continue
        if not poke_dict.get("state"):
            continue

        poke_obj = Pokemon.from_dict(poke_dict)
        daño_estado, msj_estado = aplicar_daño_estado(poke_obj)
        if msj_estado:
            equipo[0] = poke_obj.to_dict()
            resultados.append({
                "jugador": accion["player"].get("name", "Desconocido"),
                "tipo": "estado",
                "ejecutado": True,
                "mensaje": msj_estado,
                "daño_estado": daño_estado,
            })
            if not poke_obj.esta_consciente():
                resultados.append({
                    "jugador": accion["player"].get("name", "Desconocido"),
                    "tipo": "estado",
                    "ejecutado": True,
                    "mensaje": f"¡{poke_obj.name} se ha debilitado por su estado!",
                })

    return resultados