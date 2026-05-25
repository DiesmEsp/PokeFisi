"""Función base para ejecutar un movimiento.

Este archivo está diseñado como un placeholder. En una implementación completa,
se debería usar para:
- validar el movimiento contra el Pokémon activo,
- calcular daño o efectos secundarios,
- actualizar el estado del jugador o del combate.

Payload de ejemplo:
{
  "player": "Jugador1",
  "move": "Tackle",
  "target": "Jugador2",
  "payload": {...}
}

Actualmente no hace nada: solo mantiene la firma de llamada para facilitar la
integración con `api.py`.
"""


def ejecutar_movimiento(player=None, move=None, target=None, **kwargs):
    """Stub base para ejecutar una acción de combate.

    Reemplaza esta función cuando quieras conectar la lógica de daño, estados,
    buffs, debuffs o efectos secundarios.
    """
    pass
