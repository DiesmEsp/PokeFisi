"""Módulo de exportación del orquestador.

Este archivo no contiene lógica real todavía; solo reexporta las funciones
base para que el resto de la API pueda importarlas sin importar rutas
relativas individuales.

Qué hace cada función:
- cambio_pokemon: prepara el cambio entre Pokémon.
- combat_tipe: guarda el tipo de combate que se va a usar.
- ejecutar_movimiento: prepara la ejecución de un movimiento.
- ia_level: guarda el nivel de dificultad de la IA.
- selector_pokemones: selecciona el equipo o valida la composición del equipo.

Si alguno del equipo quiere implementar la lógica real, puede hacerlo en los
archivos individuales y mantener este archivo como punto de entrada.
"""

from .cambio_pokemon import cambio_pokemon
from .combat_tipe import combat_tipe
from .ejecutar_movimiento import ejecutar_movimiento
from .ia_level import ia_level
from .selector_pokemones import selector_pokemones

__all__ = [
    "cambio_pokemon",
    "combat_tipe",
    "ejecutar_movimiento",
    "ia_level",
    "selector_pokemones",
]
