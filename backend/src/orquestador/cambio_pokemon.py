"""Función base para el cambio de Pokémon.

Este archivo está pensado como un stub. En el futuro, aquí puede ir toda la
lógica para decidir:
- qué Pokémon sale del campo,
- qué Pokémon entra,
- qué validaciones deben hacerse antes de aplicar el cambio.

Payload esperado (de forma orientativa):
{
  "player": "NombreDelJugador",
  "from_pokemon": "Pikachu",
  "to_pokemon": "Torterra",
  "payload": {...}
}

Actualmente solo queda preparada la firma de la función para que `api.py`
pueda importarla sin errores.
"""


def cambio_pokemon(player=None, from_pokemon=None, to_pokemon=None, **kwargs):
    """Stub base para cambiar el Pokémon activo del jugador.

    Aquí se debe implementar la lógica real del cambio de Pokémon cuando el
    equipo decida cómo manejar la transición.
    """
    pass
