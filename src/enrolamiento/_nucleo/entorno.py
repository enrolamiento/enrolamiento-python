"""El único lector de variables de entorno del SDK.

Lee `ENROLAMIENTO_USUARIO`, `ENROLAMIENTO_APIKEY` y `ENROLAMIENTO_WEBHOOK_SECRETO` (guía 8). Como `Interno/Entorno.php`
del SDK de PHP: el valor se lee de `os.environ` en cada llamada y no se guarda, ni al importar ni en el módulo. Un valor
vacío se devuelve tal cual (quien llama decide que vacío cuenta como que falta).

Lo que se escribe con `os.putenv` no se ve en `os.environ` (así lo documenta Python): defina la variable antes de
arrancar el proceso o con `os.environ[...] = ...`.
"""

from __future__ import annotations

import os

__all__ = ["leer"]


def leer(nombre: str) -> str | None:
    """El valor de la variable `nombre`, o `None` si no está definida."""
    return os.environ.get(nombre)
