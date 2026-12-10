"""La lectura del JSON de una respuesta (guía 5: «Un 2xx que no es JSON» y «Unicode mal formado», U2, U3 y U5).

- `leer_json(texto)`: un texto ya decodificado (U1) como JSON, con U3 y U5. Lo usan el 2xx y el `Message` del
  framework.
- `leer_cuerpo_2xx(cuerpo)`: los bytes de un 2xx en el orden de U2: decodificar, quitar un BOM, «sin datos», JSON o
  «2xx no JSON».

Nada de este módulo lanza: lo que no es JSON se devuelve como tal, y quien llama decide qué error lanzar, fuera de
cualquier bloque `except`.
"""

from __future__ import annotations

import contextlib
import json
import re
from dataclasses import dataclass
from typing import Final, Literal

from enrolamiento._nucleo.utf8 import decodificar, sin_bom, sin_surrogates

__all__ = ["BLANCO_DE_JSON", "Cuerpo2xx", "leer_cuerpo_2xx", "leer_json", "leer_json_utf8_estricto"]

BLANCO_DE_JSON: Final = " \t\n\r"
"""El blanco de la gramática de JSON, y nada más: U+00A0, NUL y U+2003 no son blanco en esta regla."""

_ESCAPE_DE_SURROGATE: Final = re.compile(r"\\u[dD][89a-fA-F]", re.ASCII)
"""Un escape que puede ser un surrogate. Da falsos positivos (`"\\\\ud800"`), que solo cuestan un recorrido."""


class _NoEsJson(ValueError):
    """Lo que lanza `parse_constant`: `NaN`, `Infinity` y `-Infinity` no son JSON (U5). Nunca sale de este módulo."""


def _rechazar_constante(_constante: str) -> object:
    raise _NoEsJson


def _entero(digitos: str) -> object:
    """Un entero de JSON. Uno más largo de lo que `int()` acepta (`sys.set_int_max_str_digits`) se lee como `float`,
    como en los SDK donde todo número es un `double`: sigue siendo JSON."""
    try:
        return int(digitos)
    except ValueError:
        pass
    return float(digitos)


def leer_json(texto: str) -> tuple[bool, object]:
    """`(True, valor)` si `texto` es exactamente un valor JSON completo, con blanco de JSON opcional alrededor;
    `(False, None)` si no lo es.

    `texto` es el resultado de U1: no trae surrogates. Se lee con `json.loads` sobre el texto, nunca sobre bytes
    (`json.loads` detecta UTF-16 por su cuenta), y con:

    - U3: cada `\\uD800`–`\\uDFFF` sin pareja, en un texto o una clave, es un U+FFFD;
    - U5: `NaN`, `Infinity` y `-Infinity` no son JSON, solos o dentro de un valor; con una clave repetida gana la
      última, en el lugar de la primera (lo que hace `dict`);
    - un documento de hasta 64 niveles se lee; uno tan profundo que agota la recursión (`RecursionError`) se trata
      como «no es JSON» (queda fuera del contrato, pero no lanza).
    """
    leido = False
    valor: object = None
    try:
        valor = json.loads(texto, parse_constant=_rechazar_constante, parse_int=_entero)
        leido = True
    except (ValueError, RecursionError):
        # `JSONDecodeError` y `_NoEsJson` son `ValueError`. No se lanza nada acá: quien llama decide, afuera.
        pass
    if not leido:
        return False, None
    if _ESCAPE_DE_SURROGATE.search(texto) is not None:
        valor = sin_surrogates(valor)
    return True, valor


def leer_json_utf8_estricto(cuerpo: bytes) -> tuple[bool, object]:
    """Como `leer_json`, pero sobre bytes que tienen que ser UTF-8 válido: un byte inválido da `(False, None)` en vez
    de un U+FFFD. No quita un BOM: un U+FEFF al comienzo no es JSON. Para lo que se firma (los webhooks), donde un
    cuerpo alterado no se repara. Nunca lanza."""
    texto: str | None = None
    with contextlib.suppress(UnicodeDecodeError):
        texto = cuerpo.decode("utf-8", "strict")
    if texto is None:
        return False, None
    return leer_json(texto)


@dataclass(frozen=True, slots=True)
class Cuerpo2xx:
    """Lo que se leyó de un 2xx.

    - `"sin_datos"`: vacío, o solo un BOM y blanco de JSON. `datos` es `None`.
    - `"valor"`: un valor JSON completo, que puede ser `None` (`null`), un texto, un número, un booleano, una lista o
      un `dict`.
    - `"no_json"`: ninguna de las dos. `datos` es `None`; quien llama lanza el `ErrorDeApi` del «2xx no JSON», que
      nunca se reintenta.

    `texto` es el cuerpo decodificado con U1, completo y sin recortar (con su BOM, si lo traía): el `cuerpo` del
    error.
    """

    tipo: Literal["sin_datos", "valor", "no_json"]
    datos: object
    texto: str


def leer_cuerpo_2xx(cuerpo: bytes) -> Cuerpo2xx:
    """Lee el cuerpo de un 2xx en el orden de U2: decodificar (U1), quitar un solo U+FEFF inicial, «sin datos» si no
    queda más que blanco de JSON, y si no, exactamente un valor JSON (U3 y U5) o «2xx no JSON». Nunca lanza."""
    texto = decodificar(cuerpo)
    sin_el_bom = sin_bom(texto)
    if sin_el_bom.strip(BLANCO_DE_JSON) == "":
        return Cuerpo2xx(tipo="sin_datos", datos=None, texto=texto)
    es_json, valor = leer_json(sin_el_bom)
    if not es_json:
        return Cuerpo2xx(tipo="no_json", datos=None, texto=texto)
    return Cuerpo2xx(tipo="valor", datos=valor, texto=texto)
