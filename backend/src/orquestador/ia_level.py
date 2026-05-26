"""Configuración del nivel de dificultad de la IA.

Este módulo almacena en variables globales la configuración de IA que
el frontend envía a través de ``/set/ia_level``. El orquestador (tus
compañeros) puede consultar estos valores llamando a ``get_ia_config()``
para decidir cómo se comportan los bots.

=== Valores de ``level`` ===
- ``"FACIL"`` → sin configuración adicional (todo ``None``).
- ``"MEDIO"`` → ``profundidad`` (entero) define la profundidad de búsqueda.
- ``"DIFICIL"`` → 4 pesos (``peso1..peso4``, floats) definen ponderaciones
  para la heurística de decisión de la IA.

=== Reglas ===
- ``MEDIO`` → profundidad se guarda, pesos son ``None``.
- ``DIFICIL`` → 4 pesos se guardan, profundidad es ``None``.
- ``FACIL`` → todo ``None``.
- ``get_ia_config()`` devuelve siempre el estado actual para que el módulo
  de bots (``backend/src/bots/``) pueda consultarlo sin necesidad de
  importar variables globales directamente.
"""

from __future__ import annotations

from typing import Any, Optional

_ia_level: Optional[str] = None
_ia_profundidad: Optional[int] = None
_ia_peso1: Optional[float] = None
_ia_peso2: Optional[float] = None
_ia_peso3: Optional[float] = None
_ia_peso4: Optional[float] = None


def ia_level(
    level: Optional[str] = None,
    profundidad: Optional[int] = None,
    peso1: Optional[float] = None,
    peso2: Optional[float] = None,
    peso3: Optional[float] = None,
    peso4: Optional[float] = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Guarda la configuración de IA recibida y la devuelve.

    Reglas aplicadas automáticamente:
    - ``MEDIO`` → solo guarda ``profundidad``, pesos a ``None``.
    - ``DIFICIL`` → solo guarda los 4 pesos, profundidad a ``None``.
    - ``FACIL`` → todo a ``None``.
    """
    global _ia_level, _ia_profundidad, _ia_peso1, _ia_peso2, _ia_peso3, _ia_peso4  # noqa: PLW0603

    if level is not None:
        _ia_level = level.upper()
    else:
        _ia_level = None

    if _ia_level == "MEDIO":
        _ia_profundidad = profundidad
        _ia_peso1 = _ia_peso2 = _ia_peso3 = _ia_peso4 = None
    elif _ia_level == "DIFICIL":
        _ia_profundidad = None
        _ia_peso1 = peso1
        _ia_peso2 = peso2
        _ia_peso3 = peso3
        _ia_peso4 = peso4
    else:
        _ia_profundidad = None
        _ia_peso1 = _ia_peso2 = _ia_peso3 = _ia_peso4 = None

    return get_ia_config()


def get_ia_config() -> dict[str, Any]:
    """Devuelve la configuración de IA almacenada."""
    return {
        "level": _ia_level,
        "profundidad": _ia_profundidad,
        "peso1": _ia_peso1,
        "peso2": _ia_peso2,
        "peso3": _ia_peso3,
        "peso4": _ia_peso4,
    }

