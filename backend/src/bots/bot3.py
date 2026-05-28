"""Bot DIFICIL con optimización evolutiva.

Reemplaza el enfoque anterior (KNN) con un algoritmo evolutivo que
optimiza los pesos de la heurística de puntuación a través de las batallas.

Estrategia:
    - Entre batallas: evolución de una población de vectores de peso
    - Decisión: scoring heurístico con pesos evolucionados
"""

from __future__ import annotations

import copy
import random
from typing import Any, Dict, List, Optional, Tuple

from src.pokemon import Pokemon
from src.movimiento import Movimiento
from src.calculos import calcular_daño, obtener_multiplicador_tipo
from src.bots.evo_optimizer import EvolutionaryOptimizer, Individual

TOP_K = 3

EPSILON_INIT = 0.10
EPSILON_MIN = 0.02
EPSILON_DECAY = 0.995

# ──────────────────────────── Helpers ────────────────────────────


def obtener_nombre(entry: Any) -> Optional[str]:
    if entry is None:
        return None
    if isinstance(entry, dict):
        return entry.get("name") or entry.get("nombre")
    if isinstance(entry, str):
        return entry
    return None


def obtener_hp(entry: Any) -> int:
    if entry is None:
        return 0
    if isinstance(entry, dict):
        hp = entry.get("current_hp")
        if hp is None:
            hp = entry.get("stats", {}).get("hp", 0)
        try:
            return int(hp or 0)
        except Exception:
            return 0
    return 0


def obtener_max_hp(entry: Any) -> int:
    if isinstance(entry, dict):
        try:
            return int(entry.get("stats", {}).get("hp", 0) or 0)
        except Exception:
            return 0
    return 0


def obtener_speed(entry: Any) -> int:
    if isinstance(entry, dict):
        try:
            return int(entry.get("stats", {}).get("speed", 0) or 0)
        except Exception:
            return 0
    return 0


def obtener_moves(entry: Any) -> List[Any]:
    if entry is None:
        return []
    if isinstance(entry, dict):
        return entry.get("moves", []) or []
    return []


def suma_hp(team: List[Dict[str, Any]]) -> int:
    total = 0
    for p in team or []:
        total += obtener_hp(p)
    return int(total)


def suma_max_hp(team: List[Dict[str, Any]]) -> int:
    total = 0
    for p in team or []:
        total += obtener_max_hp(p)
    return int(total)


# ──────────────────────── Acciones posibles ────────────────────────


def _acciones_posibles(player: Dict[str, Any]) -> List[Dict[str, Any]]:
    equipo = player.get("team", []) or []
    acciones: List[Dict[str, Any]] = []

    if not equipo:
        return acciones

    activo = equipo[0]

    if obtener_hp(activo) > 0:
        moves = obtener_moves(activo)
        for mv in moves:
            if isinstance(mv, dict):
                nombre = mv.get("nombre") or mv.get("name")
                if nombre:
                    acciones.append({"tipo": "ataque", "valor": str(nombre)})

    for p in equipo[1:]:
        if obtener_hp(p) > 0:
            acciones.append({"tipo": "cambio", "valor": obtener_nombre(p)})

    return acciones


# ──────────────────────── Danio esperado ────────────────────────


def _danio_esperado(atacante: Dict[str, Any], move_name: str, defensor: Dict[str, Any]) -> float:
    if obtener_hp(defensor) <= 0 or not move_name:
        return 0.0

    try:
        atk_obj = Pokemon.from_dict(atacante)
        def_obj = Pokemon.from_dict(defensor)
    except Exception:
        return 0.0

    mov = None
    for m in atacante.get("moves", []) or []:
        if isinstance(m, dict):
            name = m.get("nombre") or m.get("name", "")
            if name.lower() == move_name.lower():
                try:
                    mov = Movimiento.from_dict(m)
                except Exception:
                    pass
                break

    if mov is None:
        return 0.0

    precision = getattr(mov, "precision", 0) or 0
    if precision == 0:
        p_hit = 1.0
    else:
        evasion = getattr(def_obj, "evasion", 0) or 0
        p_hit = (precision / 100.0) * (1.0 - (evasion / 100.0))
        if p_hit < 0:
            p_hit = 0.0

    try:
        dmg = calcular_daño(atk_obj, mov, def_obj)
    except Exception:
        dmg = 0

    return float(dmg) * p_hit


# ──────────────────── Componentes del score ────────────────────


def _hp_team_ratio(player: Dict[str, Any]) -> float:
    total = suma_hp(player.get("team", []))
    max_total = suma_max_hp(player.get("team", []))
    if max_total == 0:
        return 0.0
    return total / max_total


def _hp_score(accion: Dict[str, Any], p1: Dict[str, Any], p2: Dict[str, Any]) -> float:
    own_ratio = _hp_team_ratio(p1)
    equipo = p1.get("team", []) or []

    if accion["tipo"] == "ataque":
        activo = equipo[0] if equipo else {}
        rival = p2.get("team", [])[0] if p2.get("team") else {}
        dmg = _danio_esperado(activo, accion["valor"], rival)
        dmg_ratio = dmg / max(obtener_max_hp(rival), 1)
        ko_bonus = 0.7 if dmg >= obtener_hp(rival) else (0.3 if dmg >= obtener_hp(rival) * 0.75 else 0.0)
        return own_ratio * 0.2 + min(dmg_ratio, 1.5) * 0.7 + ko_bonus

    entrante = next((p for p in equipo if obtener_nombre(p) == accion["valor"]), {})
    entrante_ratio = obtener_hp(entrante) / max(obtener_max_hp(entrante), 1)
    rival = p2.get("team", [])[0] if p2.get("team") else {}
    best_dmg = max((_danio_esperado(rival, mv.get("nombre") or mv.get("name", ""), entrante) for mv in (obtener_moves(rival) or []) if isinstance(mv, dict)), default=0.0)
    survival = 1.0 - best_dmg / max(obtener_max_hp(entrante), 1)
    return own_ratio * 0.25 + entrante_ratio * 0.20 + max(survival, 0) * 0.25


def _speed_score(accion: Dict[str, Any], p1: Dict[str, Any], p2: Dict[str, Any]) -> float:
    rival = p2.get("team", [])[0] if p2.get("team") else {}
    opp_speed = obtener_speed(rival)

    if accion["tipo"] == "ataque":
        own = p1.get("team", [])[0] if p1.get("team") else {}
        own_speed = obtener_speed(own)
    else:
        equipo = p1.get("team", []) or []
        entrante = next((p for p in equipo if obtener_nombre(p) == accion["valor"]), {})
        own_speed = obtener_speed(entrante)

    denom = own_speed + opp_speed
    if denom == 0:
        return 0.5
    return own_speed / denom


def _type_score(accion: Dict[str, Any], p1: Dict[str, Any], p2: Dict[str, Any]) -> float:
    rival = p2.get("team", [])[0] if p2.get("team") else {}

    if accion["tipo"] == "ataque":
        activo = p1.get("team", [])[0] if p1.get("team") else {}
        move_dict = None
        for m in activo.get("moves", []) or []:
            if isinstance(m, dict):
                name = m.get("nombre") or m.get("name", "")
                if name.lower() == accion["valor"].lower():
                    move_dict = m
                    break
        if not move_dict:
            return 0.5

        move_type = move_dict.get("tipo", "normal")
        def_types = rival.get("types", ["normal"])
        mult = obtener_multiplicador_tipo(move_type, def_types)

        atk_types = activo.get("types", [])
        stab = 1.5 if move_type.lower() in [t.lower() for t in atk_types] else 1.0

        raw = mult * stab
        if raw >= 2.0:
            return 1.0 + (raw - 2.0) * 0.15
        return raw / 2.0

    entrante = None
    for p in (p1.get("team", []) or []):
        if obtener_nombre(p) == accion["valor"]:
            entrante = p
            break
    if not entrante:
        return 0.5

    opp_moves = obtener_moves(rival)
    entering_types = entrante.get("types", ["normal"])

    if not opp_moves:
        return 0.7

    worst_mult = 1.0
    for mv in opp_moves:
        if isinstance(mv, dict):
            move_type = mv.get("tipo", "normal")
            mult = obtener_multiplicador_tipo(move_type, entering_types)
            if mult > worst_mult:
                worst_mult = mult

    opp_types = rival.get("types", ["normal"])
    best_atk = 0.0
    for mv in (obtener_moves(entrante) or []):
        if isinstance(mv, dict):
            mult = obtener_multiplicador_tipo(mv.get("tipo", "normal"), opp_types)
            best_atk = max(best_atk, mult)
    of_bonus = best_atk * 0.1

    if worst_mult == 0.0:
        return min(1.0 + of_bonus, 1.1)
    if worst_mult <= 0.5:
        return min(0.8 + of_bonus, 1.0)
    if worst_mult <= 1.0:
        return min(0.6 + of_bonus, 0.9)
    return min(0.2 + of_bonus, 0.5)


def _state_penalty(state: Optional[str]) -> float:
    if state is None:
        return 0.0
    if state == "quemado":
        return 0.5
    if state == "envenenado":
        return 0.4
    return 1.0


def _state_score(accion: Dict[str, Any], p1: Dict[str, Any], p2: Dict[str, Any]) -> float:
    activo = p1.get("team", [])[0] if p1.get("team") else {}
    rival = p2.get("team", [])[0] if p2.get("team") else {}

    own_penalty = _state_penalty(activo.get("state"))
    opp_penalty = _state_penalty(rival.get("state"))

    score = (1.0 - own_penalty) * 0.6 + opp_penalty * 0.4

    if accion["tipo"] == "cambio" and activo.get("state") is not None:
        score += 0.3

    return min(score, 1.0)


# ──────────────────── Look-ahead: riesgo de contraataque ────────────────────


def _risk_score(accion: Dict[str, Any], p1: Dict[str, Any], p2: Dict[str, Any]) -> float:
    equipo = p1.get("team", []) or []
    rival = p2.get("team", [])[0] if p2.get("team") else {}
    opp_moves = obtener_moves(rival)
    if not opp_moves or not equipo:
        return 0.5

    objetivo = None
    if accion["tipo"] == "ataque":
        objetivo = equipo[0]
    else:
        objetivo = next((p for p in equipo if obtener_nombre(p) == accion["valor"]), {})

    if not objetivo or (obtener_hp(objetivo) or 0) <= 0:
        return 0.0

    best_retaliation = 0.0
    for mv in opp_moves:
        if isinstance(mv, dict):
            dmg = _danio_esperado(rival, mv.get("nombre") or mv.get("name", ""), objetivo)
            if dmg > best_retaliation:
                best_retaliation = dmg

    my_hp = obtener_hp(objetivo)
    my_max = obtener_max_hp(objetivo)
    if my_max <= 0:
        return 0.0

    if best_retaliation >= my_hp:
        return 0.1
    return 1.0 - (best_retaliation / my_max) * 0.9


# ──────────────────── Evaluación con pesos evolucionados ────────────────────


def _evaluar(
    accion: Dict[str, Any],
    p1: Dict[str, Any],
    p2: Dict[str, Any],
    weights: List[float],
) -> float:
    """Evaluá una acción usando un vector de pesos evolucionado.

    weights = [w_hp, w_speed, w_type, w_state, w_risk, switch_base, switch_hp_scale]
    """
    score = (
        _hp_score(accion, p1, p2) * weights[0]
        + _speed_score(accion, p1, p2) * weights[1]
        + _type_score(accion, p1, p2) * weights[2]
        + _state_score(accion, p1, p2) * weights[3]
        + _risk_score(accion, p1, p2) * weights[4]
    )
    if accion["tipo"] == "cambio":
        activo = p1.get("team", [{}])[0]
        hp_pct = obtener_hp(activo) / max(obtener_max_hp(activo), 1)
        score *= weights[5] + weights[6] * (1.0 - hp_pct)
    return score


# ──────────────────── Optimizador evolutivo (persistente) ────────────────────

_optimizer: EvolutionaryOptimizer = EvolutionaryOptimizer()
_epsilon: float = EPSILON_INIT



def _load_optimizer() -> None:
    _optimizer.load()


def _save_optimizer() -> None:
    _optimizer.save()


_load_optimizer()


# ──────────────────── Entry Point ────────────────────


def ejecutar_IA_dificil(
    player1: Dict[str, Any],
    player2: Dict[str, Any],
) -> Dict[str, Any]:
    p1 = copy.deepcopy(player1)
    p2 = copy.deepcopy(player2)

    acciones = _acciones_posibles(p1)
    if not acciones:
        return {"tipo": "ataque", "valor": "Terremoto"}

    # ── Paso 1: Obtener el mejor individuo ──
    best = _optimizer.get_best()

    # ── Paso 2: Scoring y epsilon-greedy ──
    scored = [(a, _evaluar(a, p1, p2, best.weights)) for a in acciones]
    scored.sort(key=lambda x: -x[1])

    # Exploración epsilon-greedy (acotada a top-K)
    if random.random() < _epsilon:
        k = min(TOP_K, len(scored))
        best_action = random.choice([s[0] for s in scored[:k]])
    else:
        best_action = scored[0][0]

    return {"tipo": best_action["tipo"], "valor": best_action["valor"]}


# ──────────────────── Aprendizaje ────────────────────


def reset_history() -> None:
    pass


def learn_from_battle(
    won: bool,
    own_hp: float,
    opp_hp: float,
    own_max: float,
    opp_max: float,
) -> None:
    global _epsilon

    fitness = _optimizer.update_fitness(won, own_hp, opp_hp, own_max, opp_max)
    _optimizer.evolve()

    _epsilon = max(EPSILON_MIN, _epsilon * EPSILON_DECAY)
    _save_optimizer()
