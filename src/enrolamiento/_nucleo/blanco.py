"""El blanco de la guía 5, en un módulo sin dependencias: lo usan los errores y la clasificación.

`_errores.py` no puede importar `clasificador.py` (que importa los errores), así que el conjunto y el recorte viven
aquí y `clasificador.py` los vuelve a exportar.
"""

from __future__ import annotations

from typing import Final

__all__ = ["BLANCO", "recortar"]

BLANCO: Final = " \t\n\r\v\f\x00 ﻿"
"""El blanco de la guía 5, y ningún otro carácter: el espacio, `\\t`, `\\n`, `\\r`, `\\v`, `\\f`, NUL, el espacio duro
(U+00A0) y el BOM (U+FEFF). Vale en la detección de HTML y en todo recorte de la clasificación. U+2003 no es blanco."""


def recortar(texto: str) -> str:
    """`texto` sin el blanco de la guía (`BLANCO`) al comienzo ni al final. Nunca el `strip()` sin argumentos, que
    quita blanco Unicode (U+2003)."""
    return texto.strip(BLANCO)
