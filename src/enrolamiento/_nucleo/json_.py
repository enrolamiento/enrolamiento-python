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


def _cargar(texto: str) -> tuple[bool, object]:
    """`json.loads` con U5, sin lanzar: `(False, None)` si `texto` no es exactamente un valor JSON."""
    leido = False
    valor: object = None
    try:
        valor = json.loads(texto, parse_constant=_rechazar_constante, parse_int=_entero)
        leido = True
    except (ValueError, RecursionError):
        # `JSONDecodeError` y `_NoEsJson` son `ValueError`. No se lanza nada acá: quien llama decide, afuera.
        pass
    return (True, valor) if leido else (False, None)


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
    es_json, valor = _cargar(texto)
    if es_json and _ESCAPE_DE_SURROGATE.search(texto) is not None:
        valor = sin_surrogates(valor)
    return es_json, valor


def leer_json_utf8_estricto(cuerpo: bytes) -> tuple[bool, object]:
    """El cuerpo de un webhook ya verificado (guía 7, «El cuerpo»): `(True, valor)` o `(False, None)`. Nunca lanza.

    Lo firmado no se repara, se rechaza: un byte que no es UTF-8 válido o un escape `\\uD800`–`\\uDFFF` sin pareja,
    en cualquier parte del texto (un valor, una clave, también una clave repetida que pierde), dan `(False, None)`; U1
    y U3 no se aplican. Se quita un solo BOM inicial (un segundo BOM, o uno después de un blanco, deja un cuerpo que no
    es JSON). U5 sí: `NaN` no es JSON y con una clave repetida gana la última.
    """
    texto: str | None = None
    with contextlib.suppress(UnicodeDecodeError):
        texto = cuerpo.decode("utf-8", "strict")
    if texto is None:
        return False, None
    texto = sin_bom(texto)
    es_json, valor = _cargar(texto)
    if not es_json or _tiene_escape_suelto(texto):
        return False, None
    return True, valor


_ESCAPE: Final = re.compile(r"\\(?:u([0-9a-fA-F]{4})|.)", re.ASCII | re.DOTALL)
"""Un escape de JSON: `\\uXXXX` (con sus cuatro dígitos) o una barra con otro carácter."""


def _tiene_escape_suelto(texto: str) -> bool:
    """Si un JSON ya leído trae un `\\uD800`–`\\uDFFF` sin pareja. Recorre los escapes en orden: en un JSON válido
    toda barra está dentro de un texto y abre un escape, así que `\\\\ud800` (la barra escapada) no cuenta. Un par
    es un alto seguido, sin nada en medio, de un bajo."""
    alto_pendiente_en: int | None = None
    for escape in _ESCAPE.finditer(texto):
        hexadecimal = escape.group(1)
        unidad = -1 if hexadecimal is None else int(hexadecimal, 16)
        if alto_pendiente_en is not None:
            if escape.start() == alto_pendiente_en and 0xDC00 <= unidad <= 0xDFFF:
                alto_pendiente_en = None
                continue
            return True
        if 0xD800 <= unidad <= 0xDBFF:
            alto_pendiente_en = escape.end()
        elif 0xDC00 <= unidad <= 0xDFFF:
            return True
    return alto_pendiente_en is not None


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
