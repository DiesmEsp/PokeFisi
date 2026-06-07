"""Simulador de combates entre IAs para PokeFISI.

Ejecuta N combates entre dos configuraciones de IA y muestra
estadísticas de winrate, turnos promedio y HP restante.

Uso:
    python simulador.py --bot1 aleatoria --bot2 evolutivo --battles 1000
    python simulador.py --bot1 minimax --depth1 2 --bot2 evolutivo --battles 500
    python simulador.py --bot1 facil --label1 "Random" --bot2 minimax --depth2 3 --battles 100
    python simulador.py --tournament --battles 500
    python simulador.py --list-bots
"""

from __future__ import annotations

import argparse
import contextlib
import copy
import os
import random
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

# ──────── Path setup (misma lógica que test_bots.py) ────────
ROOT = Path(__file__).resolve().parents[3]
BACKEND_DIR = ROOT / "backend"
for p in [str(ROOT), str(BACKEND_DIR)]:
    if p not in sys.path:
        sys.path.insert(0, p)

# ──────── Imports del proyecto ────────
from backend.src.orquestador.selector_pokemones import selector_pokemones
from backend.src.orquestador.turno import crear_accion, ejecutar_turno
from backend.src.orquestador.cambio_pokemon import cambio_pokemon
from backend.src.orquestador import ejecutar_movimiento as orq_ejecutar

from src.bots.bot1 import ejecutar_IA_Aleatoria
from src.bots.bot2 import ejecutar_IA_heuristica
from src.bots.bot3 import ejecutar_IA_dificil

# ──────── Constantes ────────
NUM_POKEMON = 4
MAX_TURNOS = 100
FALLBACK_ACCION = {"tipo": "ataque", "valor": "Terremoto"}
BATTLE_TIMEOUT = 30.0  # segundos máximo por batalla

# ──────── Aliases de bots ────────
BOT_ALIASES: Dict[str, str] = {
    "aleatoria": "FACIL",
    "facil": "FACIL",
    "random": "FACIL",
    "minimax": "MEDIO",
    "medio": "MEDIO",
    "heuristica": "MEDIO",
    "evolutivo": "DIFICIL",
    "dificil": "DIFICIL",
    "evo": "DIFICIL",
}

BOT_DESCRIPTIONS: Dict[str, str] = {
    "FACIL": "IA Aleatoria — elige movimientos al azar",
    "MEDIO": "MiniMax con poda alfa-beta (configurable: --depth1/--depth2)",
    "DIFICIL": "Evolutivo — pesos optimizados por algoritmo evolutivo",
}


def resolve_bot_config(
    name: str,
    depth: int = 1,
    custom_label: Optional[str] = None,
) -> BotConfig:
    """Convierte un nombre de bot (alias o nivel) en un BotConfig.

    Acepta nombres amigables (aleatoria, minimax, evolutivo)
    y niveles (FACIL, MEDIO, DIFICIL) indistintamente.
    """
    key = name.strip().lower()
    level = BOT_ALIASES.get(key, key.upper())

    if level not in ("FACIL", "MEDIO", "DIFICIL"):
        raise ValueError(
            f"Bot desconocido: '{name}'. "
            f"Usa --list-bots para ver los disponibles."
        )

    if custom_label:
        label = custom_label
    elif level == "FACIL":
        label = "Aleatoria (FACIL)"
    elif level == "MEDIO":
        label = f"MiniMax (depth={depth})"
    else:
        label = "Evolutivo (DIFICIL)"

    return BotConfig(label=label, level=level, profundidad=depth)


def list_bots() -> None:
    """Imprime la lista de bots disponibles con sus alias."""
    print_header("BOTS DISPONIBLES")
    print(f"  {'Alias':<20} {'Nivel':<10} Descripción")
    print(f"  {'-'*19} {'-'*9} {'-'*40}")
    for alias, level in sorted(BOT_ALIASES.items()):
        desc = BOT_DESCRIPTIONS.get(level, "")
        print(f"  {alias:<20} {level:<10} {desc}")
    print()
    print("  Uso: python simulador.py --bot1 <alias> --bot2 <alias> --battles N")
    print("  Para MiniMax usa --depth1/--depth2 para la profundidad.")
    print_separator()

# ──────── Tipos de datos ────────


@dataclass
class BotConfig:
    """Configuración de un bot participante."""
    label: str
    level: str          # "FACIL", "MEDIO", "DIFICIL"
    profundidad: int = 1

    def __post_init__(self) -> None:
        self.level = self.level.upper()


@dataclass
class BattleResult:
    """Resultado de una batalla individual."""
    winner: str              # "p1", "p2", or "draw"
    turns: int
    p1_hp_remaining: int
    p2_hp_remaining: int
    p1_max_hp: int
    p2_max_hp: int


@dataclass
class SimulationStats:
    """Estadísticas agregadas de N batallas."""
    label_p1: str
    label_p2: str
    config_p1: BotConfig
    config_p2: BotConfig
    total_battles: int
    wins_p1: int = 0
    wins_p2: int = 0
    draws: int = 0
    turns_list: List[int] = field(default_factory=list)
    p1_hp_ratios: List[float] = field(default_factory=list)
    p2_hp_ratios: List[float] = field(default_factory=list)

    @property
    def winrate_p1(self) -> float:
        return (self.wins_p1 / max(self.total_battles, 1)) * 100

    @property
    def winrate_p2(self) -> float:
        return (self.wins_p2 / max(self.total_battles, 1)) * 100

    @property
    def winrate_draw(self) -> float:
        return (self.draws / max(self.total_battles, 1)) * 100

    @property
    def avg_turns(self) -> float:
        if not self.turns_list:
            return 0.0
        return sum(self.turns_list) / len(self.turns_list)

    @property
    def avg_hp_ratio_p1(self) -> float:
        if not self.p1_hp_ratios:
            return 0.0
        return sum(self.p1_hp_ratios) / len(self.p1_hp_ratios)

    @property
    def avg_hp_ratio_p2(self) -> float:
        if not self.p2_hp_ratios:
            return 0.0
        return sum(self.p2_hp_ratios) / len(self.p2_hp_ratios)


# ──────── Helpers ────────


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


def obtener_nombre(entry: Any) -> Optional[str]:
    if entry is None:
        return None
    if isinstance(entry, dict):
        return entry.get("name") or entry.get("nombre")
    if isinstance(entry, str):
        return entry
    return None


def suma_hp(team: List[Dict[str, Any]]) -> int:
    return sum(obtener_hp(p) for p in (team or []))


def suma_max_hp(team: List[Dict[str, Any]]) -> int:
    return sum(obtener_max_hp(p) for p in (team or []))


def auto_switch_if_needed(player: Dict[str, Any]) -> None:
    """Si el Pokemon activo está KO, cambia al primer Pokemon consciente."""
    team = player.get("team", [])
    if not team:
        return
    if obtener_hp(team[0]) > 0:
        return
    for i in range(1, len(team)):
        if obtener_hp(team[i]) > 0:
            nombre = obtener_nombre(team[i])
            if nombre:
                player["team"] = cambio_pokemon(player=player, to_pokemon=nombre)
            return


def all_ko(team: List[Dict[str, Any]]) -> bool:
    """True si todos los Pokemon del equipo están KO."""
    return all(obtener_hp(p) <= 0 for p in (team or []))


# ──────── Construcción de estados ────────


def build_team() -> List[Dict[str, Any]]:
    """Construye un equipo aleatorio de 4 Pokemon usando el selector oficial."""
    return selector_pokemones(player={"tipo": "IA"}, team=None)


def build_player_state(team: List[Dict[str, Any]], config: BotConfig) -> Dict[str, Any]:
    """Crea un dict de jugador IA a partir de un equipo y configuración."""
    state: Dict[str, Any] = {
        "name": config.label,
        "tipo": "IA",
        "nivel": config.level,
        "profundidad": config.profundidad if config.level == "MEDIO" else None,
        "peso1": None,
        "peso2": None,
        "peso3": None,
        "peso4": None,
        "team": copy.deepcopy(team),
        "state": "waiting",
        "metadata": {},
        "animation": {},
    }

    if config.level == "DIFICIL":
        state["peso1"] = 0.55
        state["peso2"] = 0.10
        state["peso3"] = 0.25
        state["peso4"] = 0.10

    return state


# ──────── Enrutamiento de bots ────────


def ejecutar_bot(config: BotConfig, player: Dict[str, Any], opponent: Dict[str, Any]) -> Dict[str, Any]:
    """Ejecuta el bot correspondiente según la configuración y devuelve la acción."""
    try:
        if config.level == "FACIL":
            return ejecutar_IA_Aleatoria(player, opponent)
        elif config.level == "MEDIO":
            return ejecutar_IA_heuristica(player, opponent, config.profundidad)
        elif config.level == "DIFICIL":
            return ejecutar_IA_dificil(player, opponent)
        else:
            return FALLBACK_ACCION
    except Exception:
        return FALLBACK_ACCION


# ──────── Núcleo de la batalla ────────


def simulate_battle(config1: BotConfig, config2: BotConfig) -> BattleResult:
    """Simula una batalla completa entre dos bots y devuelve el resultado."""

    team1 = build_team()
    team2 = build_team()

    p1 = build_player_state(team1, config1)
    p2 = build_player_state(team2, config2)

    turns = 0
    _start = time.time()

    while turns < MAX_TURNOS:
        if time.time() - _start > BATTLE_TIMEOUT:
            break
        turns += 1

        # Auto-switch por KO del turno anterior
        auto_switch_if_needed(p1)
        auto_switch_if_needed(p2)

        # Verificar game over
        if all_ko(p1["team"]):
            return _result(p2, p1, turns, "p2")
        if all_ko(p2["team"]):
            return _result(p1, p2, turns, "p1")

        # Ambos bots deciden su acción
        action1 = ejecutar_bot(config1, p1, p2)
        action2 = ejecutar_bot(config2, p2, p1)

        # Crear acciones para el turno
        acc1 = crear_accion(
            player_dict=p1,
            tipo=action1["tipo"],
            valor_accion=action1["valor"],
            target_dict=p2 if action1["tipo"] == "ataque" else None,
        )
        acc2 = crear_accion(
            player_dict=p2,
            tipo=action2["tipo"],
            valor_accion=action2["valor"],
            target_dict=p1 if action2["tipo"] == "ataque" else None,
        )

        # Ejecutar turno (las mutaciones se aplican a p1/p2 directamente)
        try:
            ejecutar_turno(acc1, acc2)
        except Exception:
            break

    # Determinar ganador por HP restante
    hp1 = suma_hp(p1["team"])
    hp2 = suma_hp(p2["team"])
    if hp1 > hp2:
        return _result(p1, p2, turns, "p1")
    elif hp2 > hp1:
        return _result(p2, p1, turns, "p2")
    else:
        return _draw_result(p1, p2, turns)


def _result(winner: Dict[str, Any], loser: Dict[str, Any], turns: int, winner_label: str) -> BattleResult:
    return BattleResult(
        winner=winner_label,
        turns=turns,
        p1_hp_remaining=suma_hp(winner["team"]) if winner_label == "p1" else suma_hp(loser["team"]),
        p2_hp_remaining=suma_hp(loser["team"]) if winner_label == "p1" else suma_hp(winner["team"]),
        p1_max_hp=suma_max_hp(winner["team"]) if winner_label == "p1" else suma_max_hp(loser["team"]),
        p2_max_hp=suma_max_hp(loser["team"]) if winner_label == "p1" else suma_max_hp(winner["team"]),
    )


def _draw_result(p1: Dict[str, Any], p2: Dict[str, Any], turns: int) -> BattleResult:
    return BattleResult(
        winner="draw",
        turns=turns,
        p1_hp_remaining=suma_hp(p1["team"]),
        p2_hp_remaining=suma_hp(p2["team"]),
        p1_max_hp=suma_max_hp(p1["team"]),
        p2_max_hp=suma_max_hp(p2["team"]),
    )


# ──────── Simulación de múltiples batallas ────────


def _fmt_hp_ratio(hp: int, max_hp: int) -> str:
    pct = hp / max(max_hp, 1) * 100
    return f"{hp}/{max_hp} ({pct:.1f}%)"


def run_simulation(
    config1: BotConfig,
    config2: BotConfig,
    num_battles: int,
    verbose: bool = True,
) -> SimulationStats:
    """Ejecuta N batallas entre dos configuraciones y acumula estadísticas.

    Si verbose=True, imprime el resultado de cada batalla en tiempo real.
    """
    stats = SimulationStats(
        label_p1=config1.label,
        label_p2=config2.label,
        config_p1=config1,
        config_p2=config2,
        total_battles=num_battles,
    )

    digits = len(str(num_battles))

    for i in range(num_battles):
        with open(os.devnull, "w") as devnull:
            with contextlib.redirect_stdout(devnull), contextlib.redirect_stderr(devnull):
                result = simulate_battle(config1, config2)

        if result.winner == "p1":
            stats.wins_p1 += 1
            winner_name = config1.label
        elif result.winner == "p2":
            stats.wins_p2 += 1
            winner_name = config2.label
        else:
            stats.draws += 1
            winner_name = "EMPATE"

        stats.turns_list.append(result.turns)
        stats.p1_hp_ratios.append(
            result.p1_hp_remaining / max(result.p1_max_hp, 1)
        )
        stats.p2_hp_ratios.append(
            result.p2_hp_remaining / max(result.p2_max_hp, 1)
        )

        if verbose:
            hp1_str = _fmt_hp_ratio(result.p1_hp_remaining, result.p1_max_hp)
            hp2_str = _fmt_hp_ratio(result.p2_hp_remaining, result.p2_max_hp)
            print(
                f"  Batalla {i+1:{digits}d}/{num_battles} "
                f"({result.turns:2d} turnos)  "
                f"Ganador: {winner_name:<20}  "
                f"HP: [{hp1_str}] vs [{hp2_str}]"
            )

    return stats


# ──────── Torneo (todos contra todos) ────────


def generar_configs_torneo(include_deep: bool = False) -> List[BotConfig]:
    """Genera configuraciones de IA para el torneo.

    Por defecto usa depth=1 para MiniMax (rápido). Con include_deep=True
    añade depth=2 (nota: depth>=2 es extremadamente lento por la
    naturaleza exponencial del minimax).
    """
    configs: List[BotConfig] = [
        BotConfig(label="Aleatoria (FACIL)", level="FACIL"),
    ]
    configs.append(BotConfig(
        label="MiniMax (depth=1)",
        level="MEDIO",
        profundidad=1,
    ))
    if include_deep:
        configs.append(BotConfig(
            label="MiniMax (depth=2)",
            level="MEDIO",
            profundidad=2,
        ))
    configs.append(BotConfig(label="Evolutivo (DIFICIL)", level="DIFICIL"))
    return configs


def run_tournament_configs(configs: List[BotConfig], num_battles: int, verbose: bool = False) -> Dict[Tuple[str, str], SimulationStats]:
    """Ejecuta un torneo round-robin entre las configuraciones dadas."""
    results: Dict[Tuple[str, str], SimulationStats] = {}

    for i in range(len(configs)):
        for j in range(i + 1, len(configs)):
            c1, c2 = configs[i], configs[j]
            print(f"  {c1.label} vs {c2.label}...", end=" ", flush=True)
            stats = run_simulation(c1, c2, num_battles, verbose=verbose)
            results[(c1.label, c2.label)] = stats
            print(f"{stats.wins_p1}/{stats.wins_p2}/{stats.draws} (p1/p2/draw)")

    return results


# ──────── Visualización ────────


def print_separator(char: str = "=", width: int = 72) -> None:
    print(char * width)


def print_header(title: str) -> None:
    print_separator()
    print(f"  {title}")
    print_separator()


def print_results(stats: SimulationStats) -> None:
    """Muestra los resultados de una simulación en formato tabla."""
    label1 = stats.label_p1
    label2 = stats.label_p2
    total = stats.total_battles

    config1_desc = f"{stats.config_p1.level}"
    if stats.config_p1.level == "MEDIO":
        config1_desc += f" (depth={stats.config_p1.profundidad})"
    config2_desc = f"{stats.config_p2.level}"
    if stats.config_p2.level == "MEDIO":
        config2_desc += f" (depth={stats.config_p2.profundidad})"

    print_separator("-")
    print(f"  {label1} [{config1_desc}] vs  {label2} [{config2_desc}]")
    print(f"  Batallas: {total}")
    print_separator("-")

    # Calcular anchos de columna
    col_w = max(len(label1), len(label2), 12) + 2

    def fmt_row(name: str, wins: int, rate: float) -> str:
        return (
            f"  {name:<{col_w}} │ {wins:>{len(str(total))}}/{total} "
            f"│ {rate:>6.2f}%"
        )

    print(f"  {'':>{col_w}} │ {'Victorias':>{len(str(total))+2}} │ {'Winrate':>7}")
    print(f"  {'-'*col_w}-│-{'-'*(len(str(total))+2)}-│-{'-'*7}")
    print(fmt_row(f">{label1} (p1)", stats.wins_p1, stats.winrate_p1))
    print(fmt_row(f">{label2} (p2)", stats.wins_p2, stats.winrate_p2))
    print(fmt_row("Empates", stats.draws, stats.winrate_draw))
    print_separator("-")

    # Estadísticas adicionales
    print(f"  Turnos promedio:        {stats.avg_turns:.1f}")
    print(f"  HP restante promedio:")
    print(f"    {label1}: {stats.avg_hp_ratio_p1 * 100:.1f}%")
    print(f"    {label2}: {stats.avg_hp_ratio_p2 * 100:.1f}%")
    print()


def print_tournament_results(tournament_results: Dict[Tuple[str, str], SimulationStats], configs: Optional[List[BotConfig]] = None) -> None:
    """Muestra los resultados del torneo como una matriz de winrates."""
    if configs is None:
        configs = generar_configs_torneo()
    labels = [c.label for c in configs]
    n = len(labels)

    print_header("MATRIZ DE WINRATES (fila vence a columna)")
    print()

    # Calcular ancho de columna
    max_label = max(len(l) for l in labels)
    col_w = max(max_label + 2, 12)

    # Encabezado
    header = f"  {'':>{col_w}}"
    for l in labels:
        header += f" │ {l[:col_w-1]:>{col_w-1}}"
    print(header)
    print(f"  {'-'*col_w}-│-{'-'*col_w * n}")

    for i in range(n):
        row = f"  {labels[i]:>{col_w}}"
        for j in range(n):
            if i == j:
                row += f" │ {'':>{col_w-1}}"
            else:
                key = (labels[i], labels[j]) if i < j else (labels[j], labels[i])
                stats = tournament_results.get(key)
                if stats:
                    if i < j:
                        winrate = stats.winrate_p1 if stats.label_p1 == labels[i] else stats.winrate_p2
                    else:
                        winrate = stats.winrate_p2 if stats.label_p2 == labels[i] else stats.winrate_p1
                    row += f" │ {winrate:>{col_w-2}.1f}%"
                else:
                    row += f" │ {'?':>{col_w-1}}"
        print(row)
    print()
    print("  Los valores representan el % de victorias del bot de la fila")
    print("  sobre el bot de la columna.")
    print()

    # Mostrar detalles de cada enfrentamiento
    print_header("DETALLE POR ENFRENTAMIENTO")
    for stats in tournament_results.values():
        print_results(stats)


# ──────── Modo interactivo ────────

_INTERACTIVE_BOTS: List[Dict[str, Any]] = [
    {"num": 1, "label": "Aleatoria", "level": "FACIL", "desc": "elige movimientos al azar"},
    {"num": 2, "label": "MiniMax", "level": "MEDIO", "desc": "poda alfa-beta (configurable: profundidad)"},
    {"num": 3, "label": "Evolutivo", "level": "DIFICIL", "desc": "pesos optimizados por algoritmo evolutivo"},
]


def _input_int(prompt: str, min_val: int, max_val: int, default: int = 0) -> int:
    while True:
        raw = input(prompt).strip()
        if not raw and default:
            return default
        try:
            val = int(raw)
            if min_val <= val <= max_val:
                return val
        except ValueError:
            pass
        print(f"  Ingrese un número entre {min_val} y {max_val}.")


def interactive_setup() -> Tuple[BotConfig, BotConfig, int]:
    """Menú interactivo para elegir bots y cantidad de batallas."""
    print_header("CONFIGURACIÓN DE LA SIMULACIÓN")
    print("  Seleccione los bots que participarán y la cantidad de batallas.")
    print()

    # ── Mostrar bots disponibles ──
    print(f"  {'#'}  {'Bot':<20} {'Nivel':<12} Descripción")
    print(f"  {'-'*3} {'-'*20} {'-'*12} {'-'*40}")
    for b in _INTERACTIVE_BOTS:
        print(f"  {b['num']})  {b['label']:<20} {b['level']:<12} {b['desc']}")
    print()

    # ── Seleccionar Bot 1 ──
    n1 = _input_int("  Bot 1 (1-3): ", 1, len(_INTERACTIVE_BOTS))
    info1 = _INTERACTIVE_BOTS[n1 - 1]
    depth1 = 1
    if info1["level"] == "MEDIO":
        depth1 = _input_int(
            "  Profundidad MiniMax (1-5) [1]: ", 1, 5, default=1
        )
    label1 = info1["label"]
    if info1["level"] == "MEDIO":
        label1 += f" (depth={depth1})"
    config1 = BotConfig(label=label1, level=info1["level"], profundidad=depth1)

    # ── Seleccionar Bot 2 ──
    n2 = _input_int("  Bot 2 (1-3): ", 1, len(_INTERACTIVE_BOTS))
    info2 = _INTERACTIVE_BOTS[n2 - 1]
    depth2 = 1
    if info2["level"] == "MEDIO":
        depth2 = _input_int(
            "  Profundidad MiniMax (1-5) [1]: ", 1, 5, default=1
        )
    label2 = info2["label"]
    if info2["level"] == "MEDIO":
        label2 += f" (depth={depth2})"
    config2 = BotConfig(label=label2, level=info2["level"], profundidad=depth2)

    # ── Cantidad de batallas ──
    num = _input_int(
        "  Cantidad de batallas [1000]: ", 1, 1_000_000, default=1000
    )

    print()
    print_separator("-")
    print(f"  {config1.label} vs {config2.label}  —  {num} batalla(s)")
    print_separator("-")
    print()

    return config1, config2, num


# ──────── Punto de entrada ────────


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Simulador de combates entre IAs para PokeFISI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Ejemplos:
  python simulador.py --bot1 aleatoria --bot2 evolutivo --battles 1000
  python simulador.py --bot1 minimax --depth1 2 --bot2 evolutivo --battles 500
  python simulador.py --bot1 facil --label1 "Random" --bot2 minimax --depth2 3 --battles 100
  python simulador.py --tournament --battles 500
  python simulador.py --list-bots
        """,
    )

    parser.add_argument(
        "--bot1", "--p1", type=str, default=None,
        help="Nombre o alias del bot 1 (aleatoria, minimax, evolutivo, FACIL, MEDIO, DIFICIL)",
    )
    parser.add_argument(
        "--label1", type=str, default=None,
        help="Etiqueta personalizada para el bot 1 en la tabla de resultados",
    )
    parser.add_argument(
        "--depth1", type=int, default=1,
        help="Profundidad de búsqueda para MiniMax (bot 1) [1]",
    )
    parser.add_argument(
        "--bot2", "--p2", type=str, default=None,
        help="Nombre o alias del bot 2 (aleatoria, minimax, evolutivo, FACIL, MEDIO, DIFICIL)",
    )
    parser.add_argument(
        "--label2", type=str, default=None,
        help="Etiqueta personalizada para el bot 2 en la tabla de resultados",
    )
    parser.add_argument(
        "--depth2", type=int, default=1,
        help="Profundidad de búsqueda para MiniMax (bot 2) [1]",
    )
    parser.add_argument(
        "--battles", "--n", type=int, default=1000,
        help="Número de batallas a simular [1000]",
    )
    parser.add_argument(
        "--tournament", action="store_true",
        help="Ejecuta torneo round-robin entre todas las configuraciones",
    )
    parser.add_argument(
        "--include-deep", action="store_true",
        help="Incluir MiniMax con depth=2 en el torneo (MUY lento)",
    )
    parser.add_argument(
        "--seed", type=int, default=None,
        help="Semilla para el generador aleatorio (reproducibilidad)",
    )
    parser.add_argument(
        "--list-bots", action="store_true",
        help="Muestra los bots disponibles con sus alias y termina",
    )
    parser.add_argument(
        "--verbose", "-v", action="store_true", default=True,
        help="Muestra resultado de cada batalla en tiempo real [True]",
    )
    parser.add_argument(
        "--no-verbose", action="store_false", dest="verbose",
        help="Oculta el detalle por batalla, solo muestra resumen final",
    )

    return parser.parse_args()


def main() -> None:
    if sys.stdout.encoding != "utf-8":
        sys.stdout.reconfigure(encoding="utf-8")

    args = parse_args()

    if args.list_bots:
        list_bots()
        return

    if args.seed is not None:
        random.seed(args.seed)

    if args.tournament:
        print_header("TORNEO DE IAs")
        print(f"  Batallas por enfrentamiento: {args.battles}")
        if args.include_deep:
            print("  Incluyendo MiniMax depth=2 (puede ser lento)")
        print()
        configs = generar_configs_torneo(include_deep=args.include_deep)
        results = run_tournament_configs(configs, args.battles, verbose=args.verbose)
        print_tournament_results(results, configs)
        return

    # ── Determinar modo: interactivo vs CLI ──
    if args.bot1 is not None or args.bot2 is not None:
        config1 = resolve_bot_config(args.bot1 or "ALEATORIA", args.depth1, args.label1)
        config2 = resolve_bot_config(args.bot2 or "DIFICIL", args.depth2, args.label2)
        num_battles = args.battles
    else:
        config1, config2, num_battles = interactive_setup()

    print_header("SIMULACIÓN DE COMBATES IA vs IA")
    print(f"  Bot 1: {config1.label} [{config1.level}]", end="")
    if config1.level == "MEDIO":
        print(f" depth={config1.profundidad}", end="")
    print()
    print(f"  Bot 2: {config2.label} [{config2.level}]", end="")
    if config2.level == "MEDIO":
        print(f" depth={config2.profundidad}", end="")
    print()
    print(f"  Batallas: {num_battles}")
    print()

    start = time.time()
    stats = run_simulation(config1, config2, num_battles, verbose=args.verbose)
    elapsed = time.time() - start

    print()
    print_results(stats)
    print(f"  Tiempo total: {elapsed:.1f}s  ({elapsed/num_battles*1000:.1f}ms por batalla)")
    print_separator()


if __name__ == "__main__":
    main()
