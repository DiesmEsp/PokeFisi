import copy
from typing import Any, Dict, List, Optional, Tuple, Callable

from backend.src.player import Player
from backend.src.pokemon import Pokemon
from backend.src.movimiento import Movimiento
from backend.src.orquestador.turno import crear_accion, ejecutar_turno
from backend.src.calculos import calcular_daño


def _to_dict(player: Any) -> Dict[str, Any]:
    """Asegura que el jugador esté en formato dict (serializable)."""
    if isinstance(player, Player):
        return player.to_dict()
    return copy.deepcopy(player or {})


def obtener_nombre(entry: Any) -> Optional[str]:
    """Extrae el nombre de una entrada de team que puede ser dict, Pokemon o str."""
    if entry is None:
        return None
    if isinstance(entry, Pokemon):
        return getattr(entry, "name", None)
    if isinstance(entry, dict):
        return entry.get("name") or entry.get("nombre")
    if isinstance(entry, str):
        return entry
    return None


def obtener_hp(entry: Any) -> int:
    """Extrae el HP actual de una entrada de team (Pokemon o dict). Devuelve 0 si no puede."""
    if entry is None:
        return 0
    if isinstance(entry, Pokemon):
        try:
            return int(getattr(entry, "current_hp", 0) or 0)
        except Exception:
            return 0
    if isinstance(entry, dict):
        hp = entry.get("current_hp")
        if hp is None:
            hp = entry.get("stats", {}).get("hp", 0)
        try:
            return int(hp or 0)
        except Exception:
            return 0
    try:
        return int(entry)
    except Exception:
        return 0


def obtener_moves(entry: Any) -> List[Any]:
    """Devuelve la lista de movimientos de una entrada de team.

    Puede devolver objetosMovimiento, dicts con 'name'/'nombre' o listas vacías.
    """
    if entry is None:
        return []
    if isinstance(entry, Pokemon):
        return getattr(entry, "moves", []) or []
    if isinstance(entry, dict):
        return entry.get("moves", []) or []
    return []


def normalizar_player_dict(player: Any) -> Dict[str, Any]:
    """Obtiene un dict serializable del player y garantiza que team contenga dicts.

    Convierte instancias de Pokemon en dicts llamando a to_dict().
    No realiza lookup externo; asume que los objetos están en memoria.
    """
    pd = _to_dict(player)
    team = pd.get("team", []) or []
    normalized: List[Dict[str, Any]] = []
    for member in team:
        if isinstance(member, Pokemon):
            normalized.append(member.to_dict())
        elif isinstance(member, dict):
            normalized.append(copy.deepcopy(member))
        else:
            # fallback: nombre mínimo
            normalized.append({"name": str(member)})
    pd["team"] = normalized
    if not pd.get("current_pokemon") and normalized:
        pd["current_pokemon"] = normalized[0].get("name")
    return pd


def suma_hp(team: List[Dict[str, Any]]) -> int:
    """Suma los current_hp (o stats.hp si falta) de un equipo."""
    total = 0
    for p in team or []:
        total += obtener_hp(p)
    return int(total)


def calcular_hojas(player1: Any, player2: Any) -> float:
    """Heurística simple: diferencia absoluta de HP (IA - rival).

    Recibe Players o dicts serializados.
    """
    p1 = _to_dict(player1)
    p2 = _to_dict(player2)
    hp1 = suma_hp(p1.get("team", []))
    hp2 = suma_hp(p2.get("team", []))
    return float(hp1 - hp2)


def _acciones_posibles(player: Any) -> List[Dict[str, Any]]:
    """Genera la lista de acciones posibles para un jugador.

    Acciones: {'tipo': 'ataque', 'move': 'Nombre'} o {'tipo':'cambio','to_pokemon':'Nombre'}
    Reglas básicas:
    - Humano: hasta 4 movimientos del activo + cambios a pokémones vivos en banca.
    - IA (nivel MEDIO): solo movimientos del activo salvo que el activo esté KO,
      en cuyo caso devolverá cambios posibles.
    """
    pd = _to_dict(player)
    equipo = pd.get("team", []) or []
    acciones: List[Dict[str, Any]] = []
    # Determinar pokemon activo: derivar de Player.team[0] si player es instancia
    activo = None
    active_name = None
    if isinstance(player, Player):
        if getattr(player, "team", None):
            # Player define el pokemon activo como la posición 0
            active_name = player.team[0].name
    else:
        active_name = pd.get("current_pokemon")

    if active_name:
        for m in equipo:
            if obtener_nombre(m) == active_name:
                activo = m
                break

    # fallback al primer miembro
    if activo is None and equipo:
        activo = equipo[0]

    activo_hp = obtener_hp(activo)

    # Movimientos del activo
    moves = obtener_moves(activo)
    for mv in moves:
        if isinstance(mv, dict):
            nombre = mv.get("nombre") or mv.get("name")
            if nombre:
                acciones.append({"tipo": "ataque", "move": str(nombre)})
        elif isinstance(mv, Movimiento):
            acciones.append({"tipo": "ataque", "move": str(getattr(mv, "name", getattr(mv, "nombre", "")))})
        elif isinstance(mv, str):
            acciones.append({"tipo": "ataque", "move": mv})

    # Cambios válidos: cualquier pokemon en banca con HP>0
    cambios: List[Dict[str, Any]] = []
    for p in equipo[1:]:
        if obtener_hp(p) > 0:
            cambios.append({"tipo": "cambio", "to_pokemon": obtener_nombre(p)})

    # Lógica según tipo de jugador
    tipo = (pd.get("tipo") or "Humano").upper()
    nivel = (pd.get("nivel") or "").upper()

    if tipo == "IA":
        # Para IA nivel MEDIO: solo ataques, salvo si activo está KO -> cambios
        if activo_hp <= 0:
            return cambios
        return acciones or cambios

    # Humano u otros: movimientos + cambios
    return acciones + cambios


def _daño_esperado(atacante: Dict[str, Any], move_dict: Dict[str, Any], defensor: Dict[str, Any]) -> float:
    """Calcula daño esperado simplificado: P(acierto) * daño_det.

    Se reconstruyen objetos Pokemon/Movimiento para usar calcular_daño.
    """
    # Aceptar entradas que ya sean instancias de Pokemon o dicts completos
    try:
        if isinstance(atacante, Pokemon):
            atk_obj = atacante
        else:
            atk_obj = Pokemon.from_dict(atacante)
        if isinstance(defensor, Pokemon):
            def_obj = defensor
        else:
            def_obj = Pokemon.from_dict(defensor)
    except Exception:
        return 0.0

    # move_dict puede ser nombre o dict
    if isinstance(move_dict, str):
        # No tenemos la estructura completa del movimiento; no intentamos lookup aquí
        return 0.0

    mov = None
    try:
        if isinstance(move_dict, Movimiento):
            mov = move_dict
        else:
            mov = Movimiento.from_dict(move_dict)
    except Exception:
        return 0.0

    # Probabilidad de acierto aproximada
    precision = getattr(mov, "precision", None)
    if precision is None or precision == 0:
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


def _simular_par_acciones(p1_dict: Dict[str, Any], action1: Dict[str, Any], p2_dict: Dict[str, Any], action2: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any], bool]:
    """Simula la resolución de un par de acciones usando el orquestador de turno.

    Recibe dicts serializados (copias) y devuelve los dicts actualizados y
    un flag si el estado es terminal (un equipo sin HP).
    """
    # Trabajar sobre copias para evitar mutaciones externas
    # Normalizamos para asegurarnos de que 'team' contenga dicts serializables
    p1 = normalizar_player_dict(p1_dict)
    p2 = normalizar_player_dict(p2_dict)

    # Construir acciones usando crear_accion (maneja prioridades)
    # action: {'tipo': 'ataque'/'cambio', 'move' or 'to_pokemon'}
    a1_val = action1.get("move") if action1.get("tipo") == "ataque" else action1.get("to_pokemon")
    a2_val = action2.get("move") if action2.get("tipo") == "ataque" else action2.get("to_pokemon")

    ac1 = crear_accion(player_dict=p1, tipo=action1.get("tipo"), valor_accion=a1_val, target_dict=p2 if action1.get("tipo") == "ataque" else None)
    ac2 = crear_accion(player_dict=p2, tipo=action2.get("tipo"), valor_accion=a2_val, target_dict=p1 if action2.get("tipo") == "ataque" else None)

    # Ejecutar turno y obtener resultados; ejecutar_turno muta los dicts pasados
    _results = ejecutar_turno(ac1, ac2)

    # Extraer jugadores actualizados (crear_accion almacena 'player' dentro)
    new_p1 = ac1.get("player")
    new_p2 = ac2.get("player")

    # Terminal si alguno de los equipos tiene HP total == 0
    term = suma_hp(new_p1.get("team", [])) == 0 or suma_hp(new_p2.get("team", [])) == 0
    return new_p1, new_p2, term


def generar_arbol(player1: Player, player2: Player, profundidad: Optional[int] = None) -> Dict[str, Any]:
    """Wrapper que prepara las acciones iniciales del árbol para la IA.

    No construye todo el árbol en memoria; devuelve las acciones raíz y el
    estado inicial serializado.
    """
    p1d = _to_dict(player1)
    p2d = _to_dict(player2)
    depth = profundidad if profundidad is not None else (player1.profundidad if isinstance(player1, Player) else None)
    if depth is None:
        depth = 1

    root_actions = _acciones_posibles(p1d)
    return {"player1": p1d, "player2": p2d, "profundidad": int(depth), "root_actions": root_actions}


def ejecutar_IA_heuristica(player1: Player, player2: Player, profundidad: Optional[int] = None) -> Dict[str, Any]:
    """Ejecuta minimax con poda alfa-beta y devuelve la mejor acción para la IA.

    No ejecuta la acción; devuelve la acción para que el orquestador la aplique.
    """
    p1d = _to_dict(player1)
    p2d = _to_dict(player2)
    # Determinar profundidad: argumento > player1.profundidad > default 1
    if profundidad is None:
        profundidad = getattr(player1, "profundidad", None) if isinstance(player1, Player) else None
    if profundidad is None:
        profundidad = 1
    profundidad = int(profundidad)

    # Minimax with alpha-beta: root is maximizing over AI actions
    def _minimax_max(p1: Dict[str, Any], p2: Dict[str, Any], depth: int, alpha: float, beta: float) -> Tuple[float, Optional[Dict[str, Any]]]:
        # Terminal or depth 0
        if depth == 0 or suma_hp(p1.get("team", [])) == 0 or suma_hp(p2.get("team", [])) == 0:
            return calcular_hojas(p1, p2), None

        best_value = float("-inf")
        best_action: Optional[Dict[str, Any]] = None

        actions_ai = _acciones_posibles(p1)
        if not actions_ai:
            return calcular_hojas(p1, p2), None

        # Optional: order actions by heuristic (daño esperado descending) to improve pruning
        try:
            activo = p1.get("team", [])[0]
            defensor = p2.get("team", [])[0]
            actions_ai.sort(key=lambda a: _daño_esperado(activo, a.get("move") or {}, defensor) if a.get("tipo") == "ataque" else -1, reverse=True)
        except Exception:
            pass

        for action_ai in actions_ai:
            # Opponent will try to minimize the outcome
            min_value_for_action = float("inf")
            actions_op = _acciones_posibles(p2)
            if not actions_op:
                # If opponent has no actions, simulate with a noop (do nothing)
                # We'll treat as terminal after simulation
                try:
                    # create a dummy noop: prefer ataques if possible else noop
                    if action_ai.get("tipo") == "ataque":
                        dummy_op = {"tipo": "ataque", "move": ""}
                    else:
                        dummy_op = {"tipo": "cambio", "to_pokemon": ""}
                    new_p1, new_p2, term = _simular_par_acciones(p1, action_ai, p2, dummy_op)
                    if term:
                        v = calcular_hojas(new_p1, new_p2)
                    else:
                        v, _ = _minimax_max(new_p1, new_p2, depth - 1, alpha, beta)
                except Exception:
                    v = calcular_hojas(p1, p2)
                min_value_for_action = min(min_value_for_action, v)
            else:
                # iterate opponent responses
                # Optionally sort opponent actions to help pruning (not applied here)
                for action_op in actions_op:
                    try:
                        new_p1, new_p2, term = _simular_par_acciones(p1, action_ai, p2, action_op)
                    except Exception:
                        # If simulation fails, skip this response
                        continue

                    if term or depth - 1 == 0:
                        v = calcular_hojas(new_p1, new_p2)
                    else:
                        v, _ = _minimax_max(new_p1, new_p2, depth - 1, alpha, beta)

                    if v < min_value_for_action:
                        min_value_for_action = v

                    # Beta update for inner minimizer
                    if min_value_for_action <= alpha:
                        # Prune remaining opponent responses
                        break

            # After examining all opponent responses, update best for AI
            if min_value_for_action > best_value:
                best_value = min_value_for_action
                best_action = action_ai

            # Alpha update for maximizer
            if best_value >= beta:
                # Prune remaining AI actions
                break
            if best_value > alpha:
                alpha = best_value

        return best_value, best_action

    value, action = _minimax_max(p1d, p2d, profundidad, float("-inf"), float("inf"))
    return {"action": action, "value": float(value), "profundidad": profundidad}
