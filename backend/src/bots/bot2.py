import copy
from typing import Any, Dict, List, Optional, Tuple

from src.pokemon import Pokemon
from src.movimiento import Movimiento
from src.orquestador.turno import crear_accion, ejecutar_turno
from src.calculos import calcular_daño


def obtener_nombre(entry: Any) -> Optional[str]:
    """Extrae el nombre de un dict de Pokémon o string."""
    if entry is None:
        return None
    if isinstance(entry, dict):
        return entry.get("name") or entry.get("nombre")
    if isinstance(entry, str):
        return entry
    return None


def obtener_hp(entry: Any) -> int:
    """Extrae el HP actual de un dict de Pokémon. Devuelve 0 si no puede."""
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


def obtener_moves(entry: Any) -> List[Any]:
    """Devuelve la lista de movimientos (dicts) de un dict de Pokémon."""
    if entry is None:
        return []
    if isinstance(entry, dict):
        return entry.get("moves", []) or []
    return []


def normalizar_player_dict(player: Dict[str, Any]) -> Dict[str, Any]:
    """Obtiene una copia profunda del dict garantizando que team contenga dicts."""
    pd = copy.deepcopy(player)
    team = pd.get("team", []) or []
    normalized: List[Dict[str, Any]] = []
    for member in team:
        if isinstance(member, dict):
            normalized.append(copy.deepcopy(member))
        else:
            normalized.append({"name": str(member)})
    pd["team"] = normalized
    return pd


def suma_hp(team: List[Dict[str, Any]]) -> int:
    """Suma los current_hp de un equipo."""
    total = 0
    for p in team or []:
        total += obtener_hp(p)
    return int(total)


def calcular_hojas(player1: Dict[str, Any], player2: Dict[str, Any]) -> float:
    """Heurística simple: diferencia de HP total (IA - rival)."""
    hp1 = suma_hp(player1.get("team", []))
    hp2 = suma_hp(player2.get("team", []))
    return float(hp1 - hp2)


def _acciones_posibles(player: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Genera la lista de acciones posibles para un jugador.

    Acciones: {'tipo': 'ataque', 'valor': 'Nombre'} o {'tipo': 'cambio', 'valor': 'Nombre'}
    - Humano: movimientos del activo + cambios a Pokémon vivos en banca.
    - IA: solo movimientos del activo salvo que el activo esté KO.
    """
    equipo = player.get("team", []) or []
    acciones: List[Dict[str, Any]] = []

    if not equipo:
        return acciones

    activo = equipo[0]
    activo_hp = obtener_hp(activo)

    moves = obtener_moves(activo)
    for mv in moves:
        if isinstance(mv, dict):
            nombre = mv.get("nombre") or mv.get("name")
            if nombre:
                acciones.append({"tipo": "ataque", "valor": str(nombre)})

    cambios: List[Dict[str, Any]] = []
    for p in equipo[1:]:
        if obtener_hp(p) > 0:
            cambios.append({"tipo": "cambio", "valor": obtener_nombre(p)})

    tipo = (player.get("tipo") or "Humano").upper()

    if tipo == "IA":
        if activo_hp <= 0:
            return cambios
        return acciones or cambios

    return acciones + cambios


def _daño_esperado(atacante: Dict[str, Any], move_name: str, defensor: Dict[str, Any]) -> float:
    """Calcula daño esperado simplificado: P(acierto) * daño.

    Reconstruye objetos Pokemon/Movimiento desde los dicts para usar calcular_daño.
    """
    try:
        atk_obj = Pokemon.from_dict(atacante)
        def_obj = Pokemon.from_dict(defensor)
    except Exception:
        return 0.0

    if not move_name:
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
        daño_det = calcular_daño(atk_obj, mov, def_obj)
    except Exception:
        daño_det = 0
    return float(p_hit * daño_det)


def _simular_par_acciones(
    p1_dict: Dict[str, Any],
    action1: Dict[str, Any],
    p2_dict: Dict[str, Any],
    action2: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any], bool]:
    """Simula la resolución de un par de acciones usando el orquestador.

    Recibe y devuelve copias (no muta los originales).
    """
    p1 = normalizar_player_dict(p1_dict)
    p2 = normalizar_player_dict(p2_dict)

    a1_val = action1.get("valor")
    a2_val = action2.get("valor")

    ac1 = crear_accion(
        player_dict=p1,
        tipo=action1.get("tipo"),
        valor_accion=a1_val,
        target_dict=p2 if action1.get("tipo") == "ataque" else None,
    )
    ac2 = crear_accion(
        player_dict=p2,
        tipo=action2.get("tipo"),
        valor_accion=a2_val,
        target_dict=p1 if action2.get("tipo") == "ataque" else None,
    )

    _results = ejecutar_turno(ac1, ac2)

    new_p1 = ac1.get("player")
    new_p2 = ac2.get("player")

    term = (
        suma_hp(new_p1.get("team", [])) == 0
        or suma_hp(new_p2.get("team", [])) == 0
    )
    return new_p1, new_p2, term


def generar_arbol(
    player1: Dict[str, Any],
    player2: Dict[str, Any],
    profundidad: Optional[int] = None,
) -> Dict[str, Any]:
    """Prepara las acciones raíz del árbol para la IA."""
    p1d = copy.deepcopy(player1)
    p2d = copy.deepcopy(player2)
    depth = profundidad if profundidad is not None else 1

    root_actions = _acciones_posibles(p1d)
    return {
        "player1": p1d,
        "player2": p2d,
        "profundidad": int(depth),
        "root_actions": root_actions,
    }


def ejecutar_IA_heuristica(
    player1: Dict[str, Any],
    player2: Dict[str, Any],
    profundidad: Optional[int] = None,
) -> Dict[str, Any]:
    """Ejecuta minimax con poda alfa-beta y devuelve la mejor acción.

    No muta los parámetros; todo el trabajo se hace sobre copias.
    Retorna {'tipo': ..., 'valor': ...} para que el orquestador la ejecute.
    """
    p1d = copy.deepcopy(player1)
    p2d = copy.deepcopy(player2)
    if profundidad is None:
        profundidad = p1d.get("profundidad") or 1
    profundidad = int(profundidad)

    def _minimax_max(
        p1: Dict[str, Any],
        p2: Dict[str, Any],
        depth: int,
        alpha: float,
        beta: float,
    ) -> Tuple[float, Optional[Dict[str, Any]]]:
        if depth == 0 or suma_hp(p1.get("team", [])) == 0 or suma_hp(p2.get("team", [])) == 0:
            return calcular_hojas(p1, p2), None

        best_value = float("-inf")
        best_action: Optional[Dict[str, Any]] = None

        actions_ai = _acciones_posibles(p1)
        if not actions_ai:
            return calcular_hojas(p1, p2), None

        try:
            activo = p1.get("team", [])[0]
            defensor = p2.get("team", [])[0]
            actions_ai.sort(
                key=lambda a: (
                    _daño_esperado(activo, a.get("valor", ""), defensor)
                    if a.get("tipo") == "ataque"
                    else -1
                ),
                reverse=True,
            )
        except Exception:
            pass

        for action_ai in actions_ai:
            min_value_for_action = float("inf")
            actions_op = _acciones_posibles(p2)

            if not actions_op:
                try:
                    dummy_op = {"tipo": "ataque", "valor": ""}
                    new_p1, new_p2, term = _simular_par_acciones(
                        p1, action_ai, p2, dummy_op
                    )
                    if term:
                        v = calcular_hojas(new_p1, new_p2)
                    else:
                        v, _ = _minimax_max(new_p1, new_p2, depth - 1, alpha, beta)
                except Exception:
                    v = calcular_hojas(p1, p2)
                min_value_for_action = min(min_value_for_action, v)
            else:
                for action_op in actions_op:
                    try:
                        new_p1, new_p2, term = _simular_par_acciones(
                            p1, action_ai, p2, action_op
                        )
                    except Exception:
                        continue

                    if term or depth - 1 == 0:
                        v = calcular_hojas(new_p1, new_p2)
                    else:
                        v, _ = _minimax_max(new_p1, new_p2, depth - 1, alpha, beta)

                    if v < min_value_for_action:
                        min_value_for_action = v

                    if min_value_for_action <= alpha:
                        break

            if min_value_for_action > best_value:
                best_value = min_value_for_action
                best_action = action_ai

            if best_value >= beta:
                break
            if best_value > alpha:
                alpha = best_value

        return best_value, best_action

    _value, action = _minimax_max(p1d, p2d, profundidad, float("-inf"), float("inf"))
    if action:
        print(f"[Bot2] Decisión minimax: tipo={action['tipo']}, valor={action['valor']} (score={_value})")
        return {"tipo": action["tipo"], "valor": action["valor"]}
    print(f"[Bot2] ⚠️ FALLBACK: minimax no encontró acción. score={_value}")
    return {"tipo": "ataque", "valor": "Terremoto"}
