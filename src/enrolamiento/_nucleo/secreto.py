"""Un valor secreto (la apikey, la cabecera `Authorization`, el valor de una cabecera) que no queda a la vista.

El objeto no guarda el valor: vive en un `weakref.WeakKeyDictionary` de este módulo, indexado por el objeto, como el
`WeakMap` de `Interno/Secreto.php` del SDK de PHP. Así `repr`, `str`, `vars`, `dir`, `pickle`, `copy`, `deepcopy` y
`gc.get_referents` del objeto no lo encuentran. La entrada se borra sola cuando el objeto se libera.

Un closure no sirve: `función.__closure__[0].cell_contents` devuelve el valor.

Lo que no se promete: el diccionario es un global de este módulo, así que quien recorra el grafo completo de objetos
(objeto → clase → métodos → `__globals__` → `_valores`) llega al valor. Lo que se protege es el objeto y lo que lo
contiene (el cliente, los errores), no el intérprete entero. Quien lo necesita lo lee con `revelar()` en el último
momento.
"""

from __future__ import annotations

import weakref
from typing import NoReturn, final

from enrolamiento._errores import ErrorDeConfiguracion

__all__ = ["Secreto", "revelar"]

_OCULTO = "[oculto]"
_NO_SE_COPIA = "Un secreto no se puede copiar ni serializar."
_SIN_VALOR = "Un secreto sin valor: no se creó con Secreto()."

_valores: weakref.WeakKeyDictionary[Secreto, str] = weakref.WeakKeyDictionary()


@final
class Secreto:
    """Guarda `valor` fuera del objeto. Se compara y se indexa por identidad."""

    # Solo `__weakref__`: el objeto no tiene dónde guardar el valor.
    __slots__ = ("__weakref__",)  # pyright: ignore[reportUninitializedInstanceVariable]

    def __init__(self, valor: str) -> None:
        _valores[self] = valor

    def __repr__(self) -> str:
        return _OCULTO

    def __str__(self) -> str:
        return _OCULTO

    def __reduce__(self) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __reduce_ex__(self, protocolo: object, /) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __getstate__(self) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __copy__(self) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __deepcopy__(self, memo: object, /) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)


def revelar(secreto: Secreto) -> str:
    """El valor del secreto. Es la única forma de leerlo: llámela en el último momento y no lo guarde."""
    valor = _valores.get(secreto)
    if valor is None:
        raise ErrorDeConfiguracion(_SIN_VALOR)
    return valor
