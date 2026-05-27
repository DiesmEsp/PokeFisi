"""Utilidades para las IAs dentro de la carpeta bots.

Estas funciones crean vistas superficiales (shallow) de los objetos Player
para permitir que las mutaciones realizadas por el orquestador sobre los
diccionarios se reflejen en los objetos Player en memoria.

Regla: las funciones aquí no realizan copias profundas — devuelven referencias
directas a player.team para que la modificación de elementos (por ejemplo
player_dict['team'][0]['current_hp']) persista.
"""
from typing import Any, Dict

from backend.src.player import Player


def player_shallow_view(player: Player) -> Dict[str, Any]:
    """Devuelve un dict que referencia directamente las estructuras internas
    del objeto Player (sin deepcopy).

    IMPORTANTE: Las funciones que reciban esta vista pueden mutar las listas y
    diccionarios dentro de "team" y esos cambios serán visibles en player.team
    porque es la misma referencia.
    """
    # Derivar el Pokémon activo de la posición 0 del team (nuevo contrato de Player)
    team_objs = getattr(player, "team", []) or []
    active_name = team_objs[0].name if team_objs else None

    # Serializar el team como lista de dicts para interoperar con el
    # orquestador (que espera dicts). No hacemos deepcopy profundo,
    # llamamos a to_dict() en cada Pokemon.
    serialized_team = [p.to_dict() for p in team_objs]

    return {
        "name": player.name,
        "numero": player.numero,
        "tipo": player.tipo,
        "nivel": player.nivel,
        "profundidad": player.profundidad,
        "team": serialized_team,
        # Mantener una clave "current_pokemon" en la vista para compatibilidad
        # con código existente, pero derivada del team.
        "current_pokemon": active_name,
        "state": player.state,
        "metadata": player.metadata,
        "animation": player.animation,
    }


def sync_player_from_dict(player_obj: Player, player_dict: Dict[str, Any]) -> None:
    """Sincroniza cambios desde un dict (posiblemente mutado por el
    orquestador) de vuelta al objeto Player en memoria.

    Esto es necesario en casos donde el orquestador re-asigna player_dict["team"]
    a una nueva lista. En ese caso, la referencia en Player.team debe actualizarse
    explícitamente.
    """
    if player_dict is None:
        return

    # Si el orquestador proporciona un team (lista de dicts/objetos), usar
    # la API de Player para normalizar y establecer el equipo.
    if "team" in player_dict:
        try:
            player_obj.set_team(player_dict.get("team") or [])
        except Exception:
            # Fallback conservador: asignar directamente si set_team falla
            player_obj.team = player_dict.get("team")

    # Compatibilidad: si existe current_pokemon en el dict, intentar mover
    # ese pokemon a la posición 0 dentro de player_obj.team.
    if "current_pokemon" in player_dict:
        try:
            cp = player_dict.get("current_pokemon")
            if cp and getattr(player_obj, "team", None):
                # buscar por nombre
                idx = next((i for i, p in enumerate(player_obj.team) if getattr(p, "name", None) == cp), None)
                if idx is not None and idx != 0:
                    # mover a la primera posición
                    p = player_obj.team.pop(idx)
                    player_obj.team.insert(0, p)
        except Exception:
            pass

    if "state" in player_dict:
        player_obj.state = player_dict.get("state")
    if "metadata" in player_dict:
        player_obj.metadata = player_dict.get("metadata")
    if "animation" in player_dict:
        player_obj.animation = player_dict.get("animation")
