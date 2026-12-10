"""Clasifica una respuesta de error de la API en su familia, regla a regla como `ClasificadorDeErrores.php`, en el
orden de la guía 5: 409 sin código, 401, 504 sin código, código en cabecera, JSON con `Message`, `CODIGO:` al comienzo
del cuerpo, y el resto como `ErrorDeNegocio` sin código.

Todo se lee del texto de U1 (U4): `mensaje`, `codigo`, `subcodigo` y `Message` nunca traen bytes inválidos. El
`cuerpo` del error es ese texto, completo.

Un mensaje en HTML (la página de un firewall o de un proxy) nunca queda en `mensaje`: va un texto fijo, y el HTML
sigue entero en `cuerpo`. Si la detección no puede decidir, el texto se trata como HTML (falla cerrado).
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Final

from enrolamiento._errores import (
    ErrorDeApi,
    ErrorDeAutenticacion,
    ErrorDeFramework,
    ErrorDeLimite,
    ErrorDeNegocio,
    ErrorDeTiempoAgotado,
)
from enrolamiento._nucleo.json_ import leer_json
from enrolamiento._nucleo.utf8 import decodificar, es_objeto, texto_sin_surrogates

__all__ = [
    "BLANCO",
    "MENSAJE_2XX_NO_JSON",
    "MENSAJE_HTML_CON_MENSAJE",
    "MENSAJE_HTML_DE_INTERMEDIARIO",
    "clasificar",
    "error_2xx_no_json",
    "es_html",
    "minusculas_ascii",
    "recortar",
]

BLANCO: Final = " \t\n\r\v\f\x00\u00a0\ufeff"
"""El blanco de la guía 5, y ningún otro carácter: el espacio, `\\t`, `\\n`, `\\r`, `\\v`, `\\f`, NUL, el espacio duro
(U+00A0) y el BOM (U+FEFF). Vale en la detección de HTML y en todo recorte de la clasificación. U+2003 no es blanco."""

MENSAJE_SIN_TEXTO: Final = "La API respondió con un error sin mensaje."
MENSAJE_LIMITE: Final = "Se excedió el número de pedidos permitido."
MENSAJE_CREDENCIALES: Final = "La API rechazó las credenciales."
MENSAJE_TIEMPO_AGOTADO: Final = "La capa de entrada cortó el pedido a los 60 segundos; el pedido puede seguir en curso."

MENSAJE_HTML_CON_MENSAJE: Final = (
    "El mensaje del error viene en HTML y no se muestra aquí; la respuesta completa está en el error."
)
"""«HTML con mensaje»: un HTML que escribió la API (con código, o en el `Message` del framework)."""

MENSAJE_HTML_DE_INTERMEDIARIO: Final = (
    "La API respondió con una página HTML y no con un error de la API; puede venir de un intermediario, como un "
    "firewall o un proxy."
)
"""«HTML de intermediario»: un HTML sin código, que no escribió la API."""

MENSAJE_2XX_NO_JSON: Final = (
    "La API respondió con éxito (status 2xx), pero con un cuerpo que no es JSON. La operación pudo realizarse: "
    "verifique su resultado antes de repetirla, porque repetirla podría hacerla dos veces (por ejemplo, timbrar folios "
    "otra vez). El SDK no la reintenta. La respuesta completa está en el error."
)
"""«2xx no JSON»."""

_CON_CODIGO: Final = re.compile(r"([A-Z][A-Z0-9_]*+):(.*)", re.ASCII | re.DOTALL)
"""`CODIGO:resto`, con el código en mayúsculas ASCII. Se usa con `fullmatch`."""

_BLANCO_EN_REGEX: Final = "[ \\t\\n\\r\\v\\f\\x00\\u00a0\\ufeff]"
_FIN_DE_ETIQUETA: Final = "(?=[ \\t\\n\\v\\f\\r>/]|\\Z)"

_MARCADO: Final = re.compile(
    "^" + _BLANCO_EN_REGEX + "*+<(?:!doctype|\\?xml|(?:html|head|body)" + _FIN_DE_ETIQUETA + ")"
    "|<(?:html|body)" + _FIN_DE_ETIQUETA,
    re.ASCII | re.IGNORECASE,
)
"""Marcado HTML o XML (guía 5, «HTML»).

1. Al comienzo, tras blanco opcional: `<!doctype`, `<?xml` o la etiqueta `html`, `head` o `body`.
2. En cualquier parte: la etiqueta `html` o `body`.

Una etiqueta termina en un espacio ASCII (espacio, `\\t`, `\\n`, `\\v`, `\\f`, `\\r`), `>`, `/` o el fin del texto.
Las mayúsculas no importan, solo en ASCII (`re.ASCII`: sin él, `İ` contaría como `i`). Sin retroceso catastrófico:
el blanco del comienzo va con un cuantificador posesivo, la primera alternativa solo calza en la posición 0, y la
segunda prueba un largo fijo en cada posición.
"""

_MAYUSCULAS_ASCII: Final = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def recortar(texto: str) -> str:
    """`texto` sin el blanco de la guía (`BLANCO`) al comienzo ni al final. Nunca el `strip()` sin argumentos, que
    quita blanco Unicode (U+2003)."""
    return texto.strip(BLANCO)


def minusculas_ascii(texto: str) -> str:
    """`texto` con solo las mayúsculas ASCII en minúsculas: `lower()` también cambia la `K` de Kelvin y la `İ`."""
    return texto.translate(_MAYUSCULAS_ASCII)


def es_html(texto: str) -> bool:
    """Si `texto` es HTML o XML según la guía 5. Si la búsqueda falla por cualquier motivo, `True`: nunca se deja
    pasar el texto sin revisar."""
    resultado = True
    try:
        resultado = _MARCADO.search(texto) is not None
    except Exception:  # noqa: BLE001 — falla cerrado; no se lanza nada desde aquí.
        resultado = True
    return resultado


def clasificar(  # noqa: PLR0911 — un return por regla de la guía 5, en su orden
    *, operacion: str, status: int, cabeceras: Mapping[str, str], cuerpo: bytes
) -> ErrorDeApi:
    """El error de una respuesta que no es 2xx. Nunca lanza.

    `cabeceras` sin importar mayúsculas: si un nombre viene repetido con otras mayúsculas, gana el último valor.
    """
    en_minusculas: dict[str, str] = {}
    for nombre, valor in cabeceras.items():
        en_minusculas[minusculas_ascii(nombre)] = valor
    codigo_en_cabecera: str | None = recortar(texto_sin_surrogates(en_minusculas.get("x-codigo-error", "")))
    if codigo_en_cabecera == "":
        codigo_en_cabecera = None
    reparado = decodificar(cuerpo)
    texto = recortar(reparado)

    if status == 409 and codigo_en_cabecera is None:
        return ErrorDeLimite(
            operacion=operacion,
            status=status,
            codigo=None,
            subcodigo=None,
            mensaje=_legible(texto, MENSAJE_LIMITE, MENSAJE_LIMITE),
            reintentable=None,
            cabeceras=en_minusculas,
            cuerpo=reparado,
        )
    if status == 401:
        de_framework = _mensaje_de_framework(reparado)
        return ErrorDeAutenticacion(
            operacion=operacion,
            status=status,
            codigo=None,
            subcodigo=None,
            mensaje=_legible(
                texto if de_framework is None else de_framework, MENSAJE_CREDENCIALES, MENSAJE_CREDENCIALES
            ),
            reintentable=None,
            cabeceras=en_minusculas,
            cuerpo=reparado,
        )
    if status == 504 and codigo_en_cabecera is None:
        return ErrorDeTiempoAgotado(
            operacion=operacion,
            status=status,
            codigo=None,
            subcodigo=None,
            mensaje=MENSAJE_TIEMPO_AGOTADO,
            reintentable=None,
            cabeceras=en_minusculas,
            cuerpo=reparado,
        )
    if codigo_en_cabecera is not None:
        subcodigo: str | None = None
        mensaje = reparado
        if reparado.startswith(codigo_en_cabecera + ":"):
            subcodigo, mensaje = _separar_subcodigo(reparado[len(codigo_en_cabecera) + 1 :])
        return ErrorDeNegocio(
            operacion=operacion,
            status=status,
            codigo=codigo_en_cabecera,
            subcodigo=subcodigo,
            mensaje=_legible(mensaje, MENSAJE_SIN_TEXTO, MENSAJE_HTML_CON_MENSAJE),
            reintentable=_reintentable(en_minusculas.get("x-reintentable")),
            cabeceras=en_minusculas,
            cuerpo=reparado,
        )
    de_framework = _mensaje_de_framework(reparado)
    if de_framework is not None:
        return ErrorDeFramework(
            operacion=operacion,
            status=status,
            codigo=None,
            subcodigo=None,
            mensaje=_legible(de_framework, MENSAJE_SIN_TEXTO, MENSAJE_HTML_CON_MENSAJE),
            reintentable=None,
            cabeceras=en_minusculas,
            cuerpo=reparado,
        )
    partes = _CON_CODIGO.fullmatch(reparado)
    if partes is not None:
        subcodigo, mensaje = _separar_subcodigo(partes.group(2))
        return ErrorDeNegocio(
            operacion=operacion,
            status=status,
            codigo=partes.group(1),
            subcodigo=subcodigo,
            mensaje=_legible(mensaje, MENSAJE_SIN_TEXTO, MENSAJE_HTML_CON_MENSAJE),
            reintentable=None,
            cabeceras=en_minusculas,
            cuerpo=reparado,
        )
    return ErrorDeNegocio(
        operacion=operacion,
        status=status,
        codigo=None,
        subcodigo=None,
        mensaje=_legible(reparado, MENSAJE_SIN_TEXTO, MENSAJE_HTML_DE_INTERMEDIARIO),
        reintentable=None,
        cabeceras=en_minusculas,
        cuerpo=reparado,
    )


def error_2xx_no_json(*, operacion: str, status: int, cabeceras: Mapping[str, str], texto: str) -> ErrorDeApi:
    """El error de un 2xx cuyo cuerpo no es JSON: la clase base, sin código, con el texto fijo «2xx no JSON» y el
    cuerpo completo (`texto`, el de U1, sin recortar). Nunca se reintenta: quien llama lo lanza tras un solo pedido."""
    return ErrorDeApi(
        operacion=operacion,
        status=status,
        codigo=None,
        subcodigo=None,
        mensaje=MENSAJE_2XX_NO_JSON,
        reintentable=None,
        cabeceras=cabeceras,
        cuerpo=texto,
    )


def _separar_subcodigo(resto: str) -> tuple[str | None, str]:
    """`SUBCODIGO:mensaje` da los dos; cualquier otro texto es mensaje sin subcódigo."""
    partes = _CON_CODIGO.fullmatch(resto)
    if partes is None:
        return None, resto
    return partes.group(1), partes.group(2)


def _mensaje_de_framework(reparado: str) -> str | None:
    """El `Message` de un cuerpo que es un objeto JSON con `Message` de texto; si no, `None`. Con U3: un surrogate
    suelto es un U+FFFD, en el `Message` y en cualquier otro campo, y nunca hace que el cuerpo deje de ser JSON."""
    if not recortar(reparado).startswith("{"):
        return None
    es_json, valor = leer_json(reparado)
    if not es_json or not es_objeto(valor):
        return None
    mensaje = valor.get("Message")
    return mensaje if isinstance(mensaje, str) else None


def _reintentable(valor: str | None) -> str | None:
    """`X-Reintentable`: `si`, `no` o `desconocido`, sin importar mayúsculas ASCII ni blanco; cualquier otro valor,
    `None`."""
    normalizado = minusculas_ascii(recortar(valor or ""))
    return normalizado if normalizado in ("si", "no", "desconocido") else None


def _legible(mensaje: str, por_omision: str, si_es_html: str) -> str:
    """`mensaje`, o `por_omision` si está vacío o en blanco, o `si_es_html` si es HTML: `mensaje` nunca queda vacío
    ni trae la página de un firewall o de un proxy."""
    if recortar(mensaje) == "":
        return por_omision
    return si_es_html if es_html(mensaje) else mensaje
