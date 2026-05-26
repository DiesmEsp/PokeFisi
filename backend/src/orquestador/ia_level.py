"""Configuración del nivel de dificultad de la IA.

Guarda el nivel y la profundidad de búsqueda para que el módulo de bots
pueda consultarlos al tomar decisiones.

Valores típicos de ``level``:
- ``"FACIL"``
- ``"MEDIO"``
- ``"DIFICIL"``
"""

from __future__ import annotations

from typing import Any, Optional

_ia_level: Optional[str] = None
_ia_profundidad: Optional[int] = None


def ia_level(
    level: Optional[str] = None,
    profundidad: Optional[int] = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Guarda el nivel de IA y la profundidad recibidos, y los devuelve.

    Si se llama sin argumentos, devuelve los valores almacenados actualmente.
    """
    global _ia_level, _ia_profundidad  # noqa: PLW0603
    if level is not None:
        _ia_level = level.upper()
    if profundidad is not None:
        _ia_profundidad = profundidad
    return {"level": _ia_level, "profundidad": _ia_profundidad}


def get_ia_config() -> dict[str, Any]:
    """Devuelve la configuración de IA almacenada."""
    return {"level": _ia_level, "profundidad": _ia_profundidad}

