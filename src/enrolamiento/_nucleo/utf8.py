"""El texto de una respuesta: las reglas U1 y U3 de la guía 5 («Unicode mal formado», `GUIDELINES.md` de
sdk-conformance).

- **U1.** El cuerpo se lee como UTF-8 una sola vez, al llegar, sea un 2xx o un error, con un U+FFFD por cada subparte
  maximal inválida. `bytes.decode("utf-8", "replace")` ya lo hace así (lo fija el corpus de `vectors-v3`). El
  `charset` del `Content-Type` se ignora.
- **U2, paso 2.** En un 2xx se quita un solo U+FEFF inicial, después de decodificar: un BOM cortado (`EF BB`) ya es un
  U+FFFD y no se confunde con uno entero.
- **U3.** `json.loads` deja un `\\uD800`–`\\uDFFF` sin pareja como un surrogate suelto, que no se puede codificar en
  UTF-8. Se recorre el resultado, claves y valores, y cada uno se cambia por U+FFFD.

Nada de este módulo lanza.
"""

from __future__ import annotations

import re
from typing import Final, TypeGuard

__all__ = [
    "BOM",
    "REEMPLAZO",
    "decodificar",
    "es_lista",
    "es_objeto",
    "sin_bom",
    "sin_surrogates",
    "texto_sin_surrogates",
    "tiene_surrogates",
]

BOM: Final = "\ufeff"
REEMPLAZO: Final = "\ufffd"

_SURROGATE: Final = re.compile("[\ud800-\udfff]")


def decodificar(cuerpo: bytes) -> str:
    """U1: `cuerpo` como UTF-8, con un U+FFFD por cada subparte maximal inválida. Nunca deja un surrogate: UTF-8 no
    puede codificarlos (`ED A0 80` son tres U+FFFD)."""
    return cuerpo.decode("utf-8", "replace")


def sin_bom(texto: str) -> str:
    """`texto` sin un U+FEFF inicial, uno solo: el segundo queda."""
    return texto[1:] if texto.startswith(BOM) else texto


def texto_sin_surrogates(texto: str) -> str:
    """`texto` con cada surrogate (U+D800–U+DFFF) cambiado por U+FFFD. En un texto de Python un par ya es un solo
    carácter, así que todo surrogate que queda está suelto."""
    if _SURROGATE.search(texto) is None:
        return texto
    return _SURROGATE.sub(REEMPLAZO, texto)


def tiene_surrogates(valor: object) -> bool:
    """Si algún texto de `valor` (claves y valores, a cualquier profundidad) trae un surrogate. Sin recursión: un
    documento profundo no agota la pila."""
    pendientes: list[object] = [valor]
    while pendientes:
        actual = pendientes.pop()
        if isinstance(actual, str):
            if _SURROGATE.search(actual) is not None:
                return True
        elif es_lista(actual):
            pendientes.extend(actual)
        elif es_objeto(actual):
            for clave, elemento in actual.items():
                pendientes.append(clave)
                pendientes.append(elemento)
    return False


def sin_surrogates(valor: object) -> object:
    """U3 sobre un valor que dio `json.loads`: cada surrogate suelto, en un texto o una clave, es un U+FFFD.

    Los textos de una lista se cambian en su lugar. Un objeto con una clave que cambia se rehace en el mismo orden;
    si dos claves quedan iguales, gana la última, en el lugar de la primera (U5), como con una clave repetida. Sin
    recursión: un documento profundo no agota la pila. Lo que no tiene surrogates se devuelve tal cual.
    """
    if isinstance(valor, str):
        return texto_sin_surrogates(valor)
    raiz = _rehacer(valor)
    pendientes: list[object] = [raiz]
    while pendientes:
        actual = pendientes.pop()
        if es_lista(actual):
            for i, elemento in enumerate(actual):
                actual[i] = _reparar_y_anotar(elemento, pendientes)
        elif es_objeto(actual):
            for clave, elemento in actual.items():
                actual[clave] = _reparar_y_anotar(elemento, pendientes)
    return raiz


def es_lista(valor: object) -> TypeGuard[list[object]]:
    """Una lista, como las que da `json.loads`."""
    return isinstance(valor, list)


def es_objeto(valor: object) -> TypeGuard[dict[str, object]]:
    """Un objeto, como los que da `json.loads`: las claves son textos."""
    return isinstance(valor, dict)


def _reparar_y_anotar(elemento: object, pendientes: list[object]) -> object:
    """Un texto, reparado; una lista o un objeto, rehecho si hace falta y anotado para recorrerlo; lo demás, igual."""
    if isinstance(elemento, str):
        return texto_sin_surrogates(elemento)
    if es_lista(elemento) or es_objeto(elemento):
        hijo = _rehacer(elemento)
        pendientes.append(hijo)
        return hijo
    return elemento


def _rehacer(contenedor: object) -> object:
    """Un objeto con alguna clave con surrogates, rehecho con las claves cambiadas; cualquier otra cosa, igual."""
    if es_objeto(contenedor) and any(_SURROGATE.search(clave) is not None for clave in contenedor):
        return {texto_sin_surrogates(clave): elemento for clave, elemento in contenedor.items()}
    return contenedor
