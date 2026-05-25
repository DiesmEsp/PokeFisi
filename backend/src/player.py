"""Modelo de jugador para PokeFisi.

Este archivo contiene la clase `Player`, que es la capa de estado que el
frontend y el backend usan para compartir información del jugador durante el
combate.

¿Qué guarda `Player`?
- name: nombre del jugador.
- numero: identificador del jugador.
- tipo: "Humano" o "IA".
- nivel y profundidad: configuración de IA si el jugador es una IA.
- team: lista de Pokémon del jugador.
- current_pokemon: Pokémon activo actualmente.
- state: estado de juego (por defecto "waiting").
- metadata: mapa libre para guardar información extra.
- animation: diccionario con información de animación cuando el frontend la
  envía por WebSocket.

¿Cómo se usa?
1. Crea una instancia con `Player(name="Jugador1")`.
2. Llama a `set_team(...)` cuando recibas el equipo.
3. Llama a `set_current_pokemon(...)` cuando cambie el Pokémon activo.
4. Llama a `set_animation(...)` si quieres guardar el estado visual.
5. Usa `to_dict()` cuando necesites serializarlo para enviarlo por JSON.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional


class Player:
    """Representa a un jugador y su estado en el combate.

    Esta clase está pensada para que el equipo de frontend, backend y orquestador
    compartan exactamente la misma estructura de datos. Si alguien agrega un
    campo nuevo aquí, lo podrá acceder de forma consistente en toda la app.
    """

    def __init__(
        self,
        name: str,
        number: int = 1,
        tipo: str = "Humano",
        nivel: Optional[str] = None,
        profundidad: Optional[int] = None,
        team: Optional[List[Any]] = None,
        current_pokemon: Optional[str] = None,
        state: str = "waiting",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Inicializa el estado de un jugador.

        Regla principal:
        - Si el jugador es IA, `nivel` se normaliza a mayúsculas.
        - Si el nivel es MEDIO, `profundidad` se usa; en otros casos se deja
          en `None`.
        - `team` se normaliza a una lista de diccionarios con la clave `name`.
        - `current_pokemon` se llena automáticamente con el primer miembro del
          equipo si existe, para que el estado sea usable desde el primer momento.
        """
        self.name = name
        self.numero = number
        self.tipo = tipo
        self.nivel = (nivel or "FACIL").upper() if tipo == "IA" else None
        self.profundidad = profundidad if self.nivel == "MEDIO" else None
        self.team = self._normalize_team(team)
        self.current_pokemon = current_pokemon or (self.team[0].get("name") if self.team else None)
        self.state = state
        self.metadata = metadata or {}
        self.animation = {}

    @staticmethod
    def _normalize_team(team: Optional[List[Any]]) -> List[Dict[str, Any]]:
        """Convierte cualquier team en una lista consistente de diccionarios.

        Acepta:
        - []
        - ["Torterra", "Pikachu"]
        - [{"name": "Torterra"}, {"name": "Pikachu"}]

        Devuelve siempre una lista de diccionarios con `name`.
        """
        normalized: List[Dict[str, Any]] = []
        for item in team or []:
            if isinstance(item, dict):
                if not item.get("name"):
                    continue
                normalized.append(item)
                continue
            normalized.append({"name": str(item)})
        return normalized

    def set_team(self, team: List[Any]) -> None:
        """Actualiza el equipo del jugador.

        Si el Pokémon actual ya no existe en el nuevo equipo, se selecciona el
        primer Pokémon del equipo para mantener un estado válido.
        """
        self.team = self._normalize_team(team)
        if self.current_pokemon not in {entry.get("name") for entry in self.team} and self.team:
            self.current_pokemon = self.team[0].get("name")

    def set_current_pokemon(self, pokemon_name: Optional[str]) -> None:
        """Cambia el Pokémon activo del jugador."""
        self.current_pokemon = pokemon_name

    def set_animation(self, data: Dict[str, Any]) -> None:
        """Almacena el estado visual del jugador.

        Este método se usa cuando llegan mensajes por WebSocket del canal
        /ws/animations. El diccionario puede contener `animation`, `player`,
        `direction` y `sprites`.
        """
        self.animation = data

    def to_dict(self) -> Dict[str, Any]:
        """Serializa el jugador a un formato JSON simple y predecible."""
        return {
            "name": self.name,
            "numero": self.numero,
            "tipo": self.tipo,
            "nivel": self.nivel,
            "profundidad": self.profundidad,
            "team": self.team,
            "current_pokemon": self.current_pokemon,
            "state": self.state,
            "metadata": self.metadata,
            "animation": self.animation,
        }

    def __repr__(self) -> str:
        """Representación breve del jugador para depuración."""
        return f"<Player {self.name} numero={self.numero} tipo={self.tipo} current={self.current_pokemon}>"
