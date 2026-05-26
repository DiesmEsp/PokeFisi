"""Modelo de jugador para PokeFisi.

Este archivo contiene la clase `Player`, que representa el estado de un
jugador durante el combate.

=== Cambio importante ===
Antes: ``team`` era ``List[Dict]`` (diccionarios planos) y existía
``current_pokemon`` como string aparte.
Ahora: ``team`` es ``List[Pokemon]`` (objetos reales con métodos como
``recibir_dano()``, ``esta_consciente()``). El Pokémon activo se deriva
**siempre** de la posición ``[0]`` del vector, por lo que ``current_pokemon``
ya no existe como atributo separado.

Atributos principales:
- name: nombre del jugador.
- numero: identificador del jugador.
- tipo: "Humano" o "IA".
- nivel, profundidad, peso1..4: configuración de IA.
- team: lista de objetos ``Pokemon`` del jugador.
- state: estado de juego (por defecto "waiting").
- metadata: mapa libre para información extra.
- animation: estado visual enviado por WebSocket.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .pokemon import Pokemon


class Player:
    """Representa a un jugador y su estado en el combate.

    Reglas de configuración de IA:
    - ``nivel == "MEDIO"`` → ``profundidad`` es requerido, ``peso1..4`` son ``None``.
    - ``nivel == "DIFICIL"`` → ``peso1..4`` son requeridos, ``profundidad`` es ``None``.
    - ``nivel == "FACIL"`` → todo es ``None``.
    - Si ``tipo != "IA"`` → todo es ``None``.
    """

    def __init__(
        self,
        name: str,
        number: int = 1,
        tipo: str = "Humano",
        nivel: Optional[str] = None,
        profundidad: Optional[int] = None,
        peso1: Optional[float] = None,
        peso2: Optional[float] = None,
        peso3: Optional[float] = None,
        peso4: Optional[float] = None,
        team: Optional[List[Any]] = None,
        state: str = "waiting",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.name = name
        self.numero = number
        self.tipo = tipo
        self.nivel = (nivel or "FACIL").upper() if tipo == "IA" else None
        self.profundidad: Optional[int] = None
        self.peso1: Optional[float] = None
        self.peso2: Optional[float] = None
        self.peso3: Optional[float] = None
        self.peso4: Optional[float] = None

        if self.nivel == "MEDIO":
            self.profundidad = profundidad
        elif self.nivel == "DIFICIL":
            self.peso1 = peso1
            self.peso2 = peso2
            self.peso3 = peso3
            self.peso4 = peso4

        self.team = self._normalize_team(team)
        self.state = state
        self.metadata = metadata or {}
        self.animation: Dict[str, Any] = {}

    @staticmethod
    def _normalize_team(team: Optional[List[Any]]) -> List[Pokemon]:
        """Convierte cualquier entrada de equipo en una lista de objetos Pokemon.

        El parámetro ``team`` acepta varios formatos porque el equipo puede
        llegar desde distintos orígenes:
        - ``["Torterra", "Pikachu"]`` → strings planos (frontend o test)
        - ``[{"name": "Torterra", "stats": {...}}, ...]`` → dicts (orquestador,
          selector_pokemones, set_team después de un cambio/ataque)
        - ``[Pokemon, Pokemon]`` → objetos ya instanciados (uso interno)

        En todos los casos se devuelve ``List[Pokemon]`` para que el resto
        del backend pueda llamar métodos como ``recibir_dano()`` o
        ``esta_consciente()`` directamente sobre los miembros del equipo.
        """
        normalized: List[Pokemon] = []
        for item in team or []:
            if isinstance(item, Pokemon):
                normalized.append(item)
            elif isinstance(item, dict):
                if not item.get("name"):
                    continue
                normalized.append(Pokemon.from_dict(item))
            else:
                # string o cualquier otra cosa → crear Pokemon mínimo
                normalized.append(Pokemon.from_dict({"name": str(item)}))
        return normalized

    def set_team(self, team: List[Any]) -> None:
        """Actualiza el equipo del jugador.

        El Pokémon activo se deriva de la posición ``[0]`` del vector,
        por lo que no es necesario indicarlo por separado.
        """
        self.team = self._normalize_team(team)

    def set_animation(self, data: Dict[str, Any]) -> None:
        """Almacena el estado visual del jugador.

        Se usa cuando llegan mensajes por WebSocket del canal
        /ws/animations.
        """
        self.animation = data

    def to_dict(self) -> Dict[str, Any]:
        """Serializa el jugador a un formato JSON simple y predecible.

        El equipo se serializa como ``List[Dict]`` (compatible con lo que
        espera el orquestador) y el Pokémon activo (posición ``[0]``) lleva
        la bandera ``"activo": true``.

        NOTA: ``current_pokemon`` fue eliminado. El frontend debe leer el
        Pokémon activo como el que tenga ``"activo": true`` en el vector.
        """
        serialized_team: List[Dict[str, Any]] = []
        for i, pokemon in enumerate(self.team):
            d = pokemon.to_dict()
            d["activo"] = i == 0
            serialized_team.append(d)

        return {
            "name": self.name,
            "numero": self.numero,
            "tipo": self.tipo,
            "nivel": self.nivel,
            "profundidad": self.profundidad,
            "peso1": self.peso1,
            "peso2": self.peso2,
            "peso3": self.peso3,
            "peso4": self.peso4,
            "team": serialized_team,
            "state": self.state,
            "metadata": self.metadata,
            "animation": self.animation,
        }

    def __repr__(self) -> str:
        equipo = f"{len(self.team)} pokemon"
        activo = self.team[0].name if self.team else "N/A"
        return (
            f"<Player {self.name} numero={self.numero} "
            f"tipo={self.tipo} activo={activo} equipo={equipo}>"
        )
