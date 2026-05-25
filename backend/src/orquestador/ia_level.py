"""Función base para configurar la IA.

Este archivo sirve como punto de extensión para el nivel de dificultad de la
IA, la profundidad de búsqueda y cualquier otro parámetro que quieras agregar
para la lógica del bot.

Valores típicos de `level`:
- FACIL
- MEDIO
- DIFICIL

La función puede ampliarse para tomar decisiones de estrategia, seleccionar
acciones o decidir qué algoritmo usar según la dificultad.
"""


def ia_level(player=None, level=None, **kwargs):
    """Stub base para ajustar el nivel de IA.

    Aquí es donde el equipo puede conectar la decisión de estrategia de la IA.
    """
    pass
