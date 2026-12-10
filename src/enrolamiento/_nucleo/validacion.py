"""Las validaciones que comparten las opciones del cliente, las de la llamada y los parámetros, como
`Interno/Validacion.php` del SDK de PHP: claves desconocidas con sugerencia (guía 3), `ambiente` (guía 2), `url_base`
(guía 9), enteros con rango y cabeceras (guía 11).

Lo que no sirve se rechaza con `Rechazo`, una excepción interna que nunca sale del SDK: quien arma el pedido la
atrapa, guarda su texto y lanza el `ErrorDeConfiguracion` fuera del `except`, sin los marcos de aquí (que tienen los
valores recibidos en sus variables locales). Los mensajes nunca copian un valor de texto (guía 6): `describir()` da
su tipo y su largo.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from typing import Final, cast
from urllib.parse import urlsplit

from enrolamiento._nucleo.clasificador import minusculas_ascii
from enrolamiento._nucleo.utf8 import texto_sin_surrogates

__all__ = [
    "MILISEGUNDOS_MAXIMOS",
    "REINTENTOS_MAXIMOS",
    "Rechazo",
    "a_una_edicion",
    "ambiente",
    "cabeceras",
    "describir",
    "entero",
    "lista_de_desconocidas",
    "nombre_para_mensaje",
    "parecida",
    "rechazar_opciones_desconocidas",
    "url_base",
    "valor_de_cabecera",
]

MILISEGUNDOS_MAXIMOS: Final = 2147483647
"""El mayor plazo, en milisegundos, que acepta `timeout_ms` o `espera_maxima_ms` (como en Node)."""

REINTENTOS_MAXIMOS: Final = 10
"""El mayor `max_reintentos` (guía 4)."""

_NOMBRE_DE_CABECERA: Final = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", re.ASCII)
"""Un token de RFC 9110: lo que vale como nombre de cabecera. Se usa con `fullmatch`."""

_FUERA_DE_CABECERA: Final = re.compile("[^\t\x20-\x7e\x80-\xff]")
"""Lo que no va en el valor de una cabecera (guía 11): controles (CR, LF, NUL…) salvo el tabulador, DEL y lo que está
sobre U+00FF."""

_CONTROLES: Final = re.compile("[\x00-\x1f\x7f]")
_LARGO_EN_MENSAJE: Final = 40
_HOSTS_LOCALES: Final = ("localhost", "127.0.0.1", "::1")
_URL_CON_CREDENCIALES: Final = re.compile(r"[^:/?#]+://[^/?#]*@", re.ASCII)


class Rechazo(Exception):
    """Un valor que no sirve. Interna: quien arma el pedido la convierte en `ErrorDeConfiguracion`."""

    def __init__(self, mensaje: str) -> None:
        super().__init__(mensaje)
        self.mensaje = mensaje


def describir(valor: object) -> str:  # noqa: PLR0911 — un return por tipo
    """Describe un valor recibido para un mensaje sin copiarlo: su tipo; de un número o un booleano, también el
    valor; de un texto, solo su largo. Nunca lanza."""
    if valor is None:
        return "None"
    if isinstance(valor, bool):
        return f"bool {valor}"
    if type(valor) is int:
        return f"int {valor}"
    if type(valor) is float:
        return f"float {valor!r}"
    if isinstance(valor, str):
        largo = len(valor)
        return f"un texto de {largo} {'carácter' if largo == 1 else 'caracteres'}"
    if isinstance(valor, (bytes, bytearray)):
        return f"bytes ({len(valor)})"
    if isinstance(valor, (list, tuple)):
        return "una lista"
    if isinstance(valor, Mapping):
        return "un dict"
    return f"un objeto {type(valor).__qualname__}"


def nombre_para_mensaje(nombre: str) -> str:
    """Una clave recibida para un mensaje: sin caracteres de control, sin surrogates sueltos (un mensaje tiene que
    poder imprimirse) y a lo más 40 caracteres (guía 3)."""
    limpio = texto_sin_surrogates(_CONTROLES.sub("", nombre))
    return limpio if len(limpio) <= _LARGO_EN_MENSAJE else limpio[:_LARGO_EN_MENSAJE] + "…"


def a_una_edicion(a: str, b: str) -> bool:
    """`True` si `a` y `b` difieren en exactamente un carácter insertado, borrado o cambiado. Una transposición son
    dos ediciones."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < len(a) and i < len(b) and a[i] == b[i]:
        i += 1
    if len(a) == len(b):
        return a[i + 1 :] == b[i + 1 :]
    return a[i + 1 :] == b[i:] if len(a) > len(b) else a[i:] == b[i + 1 :]


def parecida(nombre: str, conocidas: Iterable[str]) -> str | None:
    """La clave conocida que difiere de `nombre` solo en mayúsculas (ASCII) o, si ninguna, en una edición. Entre
    varias, la primera en orden ordinal (guía 3)."""
    ordenadas = sorted(set(conocidas))
    en_minusculas = minusculas_ascii(nombre)
    for conocida in ordenadas:
        if minusculas_ascii(conocida) == en_minusculas:
            return conocida
    for conocida in ordenadas:
        if a_una_edicion(conocida, nombre):
            return conocida
    return None


def lista_de_desconocidas(desconocidas: Iterable[str], conocidas: Iterable[str]) -> str:
    """Las claves desconocidas para un mensaje, separadas por comas, cada una con su sugerencia si la hay:
    `` `Ambiente` (¿quiso decir `ambiente`?), `otra` ``."""
    lista = tuple(conocidas)
    partes: list[str] = []
    for nombre in desconocidas:
        texto = f"`{nombre_para_mensaje(nombre)}`"
        sugerida = parecida(nombre, lista)
        partes.append(texto if sugerida is None else f"{texto} (¿quiso decir `{sugerida}`?)")
    return ", ".join(partes)


def rechazar_opciones_desconocidas(
    prefijo: str, de_que: str, recibidas: Iterable[str], conocidas: tuple[str, ...]
) -> None:
    """Rechaza las opciones que no están en `conocidas`, con sugerencia y la lista de las válidas. No mira los
    valores. `de_que` sigue a «opción» y «opciones»: `""` o `" de la llamada"`."""
    desconocidas = [nombre for nombre in recibidas if nombre not in conocidas]
    if not desconocidas:
        return
    cuantas = "no existe la opción" if len(desconocidas) == 1 else "no existen las opciones"
    validas = ", ".join(f"`{c}`" for c in conocidas)
    raise Rechazo(
        f"{prefijo}: {cuantas}{de_que} {lista_de_desconocidas(desconocidas, conocidas)}. Las opciones{de_que} son: "
        f"{validas}. Los nombres distinguen mayúsculas y minúsculas."
    )


def ambiente(prefijo: str, valor: object) -> int:
    """`ambiente` tiene que ser el `int` 0 o 1 (guía 2): ni un texto (`"0"` de una variable de entorno), ni un
    `float`, ni un booleano (`True == 1` en Python, así que se compara el tipo exacto)."""
    if type(valor) is int and valor in (0, 1):
        return valor
    consejo = " Si lo lee de una variable de entorno, conviértalo a entero." if isinstance(valor, str) else ""
    raise Rechazo(
        f"{prefijo}: `ambiente` debe ser el entero 0 (homologación) o 1 (producción); se recibió "
        f"{describir(valor)}.{consejo}"
    )


def entero(prefijo: str, nombre: str, valor: object, minimo: int, maximo: int) -> int:
    """Un `int` (no un `bool` ni un `float`) de `minimo` a `maximo`: `timeout_ms`, `max_reintentos`,
    `espera_maxima_ms`."""
    if type(valor) is int and minimo <= valor <= maximo:
        return valor
    raise Rechazo(f"{prefijo}: `{nombre}` debe ser un entero de {minimo} a {maximo}; se recibió {describir(valor)}.")


def url_base(prefijo: str, valor: object) -> str:
    """La URL base, sin `/` final (guía 9). Solo `https`, o `http` hacia la máquina local: la cabecera Basic
    viajaría en claro. Sin credenciales, query ni fragmento. El mensaje no copia la URL: podría traer credenciales o
    nombrar un host interno."""
    if not isinstance(valor, str):
        raise Rechazo(f"{prefijo}: `url_base` debe ser un texto; se recibió {describir(valor)}.")
    invalida = f"{prefijo}: `url_base` no es una URL absoluta válida (por ejemplo, https://api.enrolamiento.cl)."
    con_extras = f"{prefijo}: `url_base` no puede llevar credenciales, query ni fragmento."
    if valor == "" or any(not "\x21" <= c <= "\x7e" for c in valor):
        raise Rechazo(invalida)
    if "?" in valor or "#" in valor or _URL_CON_CREDENCIALES.match(valor) is not None:
        raise Rechazo(con_extras)
    esquema = host = None
    try:
        partes = urlsplit(valor)
        _ = partes.port  # un puerto que no es un número lanza ValueError
        esquema, host = minusculas_ascii(partes.scheme), partes.hostname
    except ValueError:
        pass
    if esquema is None or host is None or host == "" or not minusculas_ascii(valor).startswith(esquema + "://"):
        raise Rechazo(invalida)
    if not (esquema == "https" or (esquema == "http" and host in _HOSTS_LOCALES)):
        raise Rechazo(
            f"{prefijo}: `url_base` debe usar https (http solo hacia localhost, 127.0.0.1 o [::1]): las credenciales "
            "viajarían en claro."
        )
    return valor.rstrip("/")


def valor_de_cabecera(prefijo: str, que: str, valor: object) -> str:
    """El valor de una cabecera: un texto sin controles (salvo el tabulador), sin DEL y sin caracteres sobre U+00FF
    (guía 11). El mensaje no copia el valor."""
    if not isinstance(valor, str):
        raise Rechazo(f"{prefijo}: {que} debe ser un texto; se recibió {describir(valor)}.")
    if _FUERA_DE_CABECERA.search(valor) is not None:
        raise Rechazo(
            f"{prefijo}: {que} tiene caracteres que no van en una cabecera HTTP (saltos de línea, caracteres de "
            "control o fuera de Latin-1). No se envió nada."
        )
    return valor


def cabeceras(prefijo: str, valor: object) -> list[tuple[str, str]]:
    """Las `cabeceras` de las opciones: un `dict` de nombre a valor de texto, con nombres válidos en HTTP. Un valor
    `None` es una cabecera ausente (guía 3, «Ausente y nulo») y no se devuelve."""
    if not isinstance(valor, Mapping):
        raise Rechazo(f"{prefijo}: `cabeceras` va en un dict de nombre a valor; se recibió {describir(valor)}.")
    resultado: list[tuple[str, str]] = []
    for nombre, texto in cast("Mapping[object, object]", valor).items():
        if texto is None:
            continue
        if not isinstance(nombre, str) or _NOMBRE_DE_CABECERA.fullmatch(nombre) is None:
            raise Rechazo(
                f"{prefijo}: `cabeceras` va en un dict de nombre a valor, con nombres válidos en HTTP; uno de los "
                "nombres no lo es."
            )
        resultado.append((nombre, valor_de_cabecera(prefijo, f"la cabecera `{nombre}`", texto)))
    return resultado
