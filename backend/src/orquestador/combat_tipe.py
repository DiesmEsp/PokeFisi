"""Configuración del tipo de combate.

Guarda el tipo de combate seleccionado para que otras partes del
orquestador puedan consultarlo.

Valores típicos de ``combat_type``:
- ``"normal"``
- ``"doble"``
- ``"especial"``
- ``"simulacion"``
"""

from __future__ import annotations

from typing import Any, Optional

_combat_type: Optional[str] = None


def combat_tipe(combat_type: Optional[str] = None, **kwargs: Any) -> str | None:
    """Guarda el tipo de combate recibido y lo devuelve.

    Si se llama sin argumentos, devuelve el valor almacenado actualmente.
    """
    global _combat_type  # noqa: PLW0603
    if combat_type is not None:
        _combat_type = combat_type
    return _combat_type


def get_combat_type() -> str | None:
    """Devuelve el tipo de combate almacenado."""
    return _combat_type

