"""Verificación y firma de los webhooks de Enrolamiento (guía 7).

Cada entrega trae `X-Enrolamiento-Fecha` y `X-Enrolamiento-Firma: sha256=<hex>`, el HMAC-SHA256 de
`<X-Enrolamiento-Fecha>.` seguido de los bytes exactos del cuerpo, con el secreto de los webhooks como clave (el
secreto como texto UTF-8, no se decodifica de hexadecimal).

Uso, con el cuerpo crudo de la entrega::

    from enrolamiento import webhooks

    evento = webhooks.verificar(request.body, request.headers)          # Django
    evento = webhooks.verificar(request.get_data(), request.headers)    # Flask
    evento = webhooks.verificar(await request.body(), request.headers)  # FastAPI / Starlette

`verificar` lanza `ErrorDeFirma` si la entrega no pasa (responda con un 4xx y no la procese) y `ErrorDeConfiguracion`
si falta el secreto o un argumento no tiene la forma esperada.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import time
from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Protocol, cast

from enrolamiento._errores import ErrorDeConfiguracion, ErrorDeFirma
from enrolamiento._nucleo import entorno

__all__ = ["CabecerasDeWebhook", "firmar", "verificar"]

_CABECERA_FECHA = "X-Enrolamiento-Fecha"
_CABECERA_FIRMA = "X-Enrolamiento-Firma"
_PREFIJO_FIRMA = "sha256="
_TOLERANCIA_MS = 300000
_VARIABLE_DEL_SECRETO = "ENROLAMIENTO_WEBHOOK_SECRETO"

# Lo que se recorta de un valor de cabecera, como en PHP: espacio, `\t`, `\n`, `\r`, NUL, `\v` y `\f`. Nada fuera de
# ASCII (`str.strip()` sin argumentos recortaría también U+00A0, U+2003 y otros).
_BLANCO = " \t\n\r\0\x0b\x0c"
_A_MINUSCULAS = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")

# `yyyy-MM-ddTHH:mm:ss`, fracción de segundo opcional, con desfase (`-03:00`) o `Z`, solo dígitos ASCII. Se usa con
# `fullmatch`. No se usa `datetime.fromisoformat`: desde Python 3.11 acepta formas que la guía no permite (sin desfase,
# con espacio en vez de `T`, la forma básica `20261130T090000Z`, `+0300`, `+03`, semanas `2026-W48-1`, coma decimal).
# Que sea una fecha del calendario (no el 31 de febrero, no la hora 25) se comprueba aparte.
_FORMATO_FECHA = re.compile(
    r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d+))?(?:Z|([+-])(\d{2}):(\d{2}))",
    re.ASCII,
)

_SURROGATE = re.compile("[\ud800-\udfff]")

_AYUDA_CUERPO = (
    "pase el cuerpo crudo de la entrega, como bytes o texto, sin parsear: `request.body` en Django, "
    "`request.get_data()` en Flask o `await request.body()` en FastAPI. La firma cubre sus bytes exactos, y un objeto "
    "ya parseado no se puede volver a serializar igual (espacios, orden de las claves, escapes)."
)


class CabecerasDeWebhook(Protocol):
    """Las cabeceras de la entrega: un `Mapping[str, str]` cualquiera.

    Un `dict`, `request.headers` de Django, Flask (Werkzeug) o FastAPI (Starlette), o `request.META` de Django (con
    `HTTP_X_ENROLAMIENTO_FECHA`). Los nombres no distinguen mayúsculas.
    """

    def get(self, clave: str, /) -> str | None: ...

    def items(self) -> Iterable[tuple[str, str]]: ...


def verificar(
    cuerpo_crudo: bytes | str,
    cabeceras: CabecerasDeWebhook,
    *,
    secreto: str | None = None,
    tolerancia_ms: int = _TOLERANCIA_MS,
    ahora: int | None = None,
) -> dict[str, object]:
    """Verifica una entrega y devuelve su evento.

    Primero el secreto, después las cabeceras, la firma y la fecha; solo al final lee el cuerpo, que tiene que ser un
    objeto JSON en UTF-8 con `evento` de texto.

    La API puede agregar eventos nuevos. Un `evento` que esta versión del SDK no conoce se devuelve igual, sin cambios:
    deje siempre una rama por omisión para un `evento` que no reconozca (respóndale con un 2xx e ignórelo).

    Args:
        cuerpo_crudo: el cuerpo tal como llegó, sin parsear (`request.body` en Django, `request.get_data()` en Flask,
            `await request.body()` en FastAPI). La firma cubre sus bytes exactos; un texto se firma codificado en
            UTF-8.
        cabeceras: las de la entrega, sin distinguir mayúsculas (`request.headers` o un `dict`).
        secreto: el secreto de los webhooks. Por omisión, la variable de entorno `ENROLAMIENTO_WEBHOOK_SECRETO`,
            leída en cada llamada.
        tolerancia_ms: la diferencia máxima entre `X-Enrolamiento-Fecha` y el reloj, hacia atrás o hacia adelante.
            Por omisión 300000 (5 minutos).
        ahora: el reloj, en milisegundos desde 1970, para las pruebas. Por omisión, la hora actual.

    Raises:
        ErrorDeFirma: la entrega no pasó la verificación.
        ErrorDeConfiguracion: falta el secreto o un argumento no tiene la forma esperada.
    """
    if type(tolerancia_ms) is not int or tolerancia_ms < 0:
        raise ErrorDeConfiguracion("`tolerancia_ms` debe ser un entero de milisegundos, mayor o igual a 0.")
    if ahora is not None and type(ahora) is not int:
        raise ErrorDeConfiguracion("`ahora` debe ser un entero de milisegundos desde 1970.")
    _exigir_cuerpo_crudo(cuerpo_crudo, "verificar")

    clave = _clave(secreto if secreto is not None else entorno.leer(_VARIABLE_DEL_SECRETO), desde_opciones=secreto)

    fecha = _exigir_cabecera(cabeceras, _CABECERA_FECHA)
    firma = _exigir_cabecera(cabeceras, _CABECERA_FIRMA)

    cuerpo = _bytes_del_cuerpo(cuerpo_crudo)
    if cuerpo is None:
        raise ErrorDeFirma(
            "El cuerpo de la entrega es un texto que no se puede codificar en UTF-8, así que no puede ser el que se "
            "firmó: pase los bytes crudos de la entrega."
        )
    esperada = _calcular_firma(clave, fecha, cuerpo)
    if not firma.startswith(_PREFIJO_FIRMA) or not hmac.compare_digest(
        esperada.encode("ascii"), firma[len(_PREFIJO_FIRMA) :].encode("utf-8", "surrogatepass")
    ):
        raise ErrorDeFirma(
            f"La cabecera {_CABECERA_FIRMA} no corresponde al cuerpo y a {_CABECERA_FECHA}: revise el secreto y que "
            "el cuerpo sea el crudo, sin modificar."
        )

    _comprobar_fecha(fecha, tolerancia_ms, time.time_ns() // 1_000_000 if ahora is None else ahora)

    return _leer_evento(cuerpo)


def firmar(cuerpo: bytes | str, secreto: str, fecha: str | None = None) -> dict[str, str]:
    """Firma un cuerpo como lo hace la API, para las pruebas de quien integra.

    Devuelve las dos cabeceras que `verificar` exige. No lee el secreto del entorno.

    Args:
        cuerpo: los bytes exactos que se van a enviar; un texto se firma codificado en UTF-8.
        secreto: el secreto de los webhooks.
        fecha: el valor de `X-Enrolamiento-Fecha`. Por omisión, la hora actual en ISO 8601 y UTC, con milisegundos.

    Raises:
        ErrorDeConfiguracion: el secreto está vacío o un argumento no tiene la forma esperada.
    """
    _exigir_cuerpo_crudo(cuerpo, "firmar")
    # Como `object`: se valida lo que llega en tiempo de ejecución, no lo que promete la anotación.
    secreto_recibido = _sin_anotacion(secreto)
    fecha_recibida = _sin_anotacion(fecha)
    if not isinstance(secreto_recibido, str):
        raise ErrorDeConfiguracion("El secreto de los webhooks debe ser un texto.")
    clave = _clave(secreto_recibido, desde_opciones=secreto_recibido)
    if fecha_recibida is None:
        fecha = _ahora_iso()
    elif not isinstance(fecha_recibida, str):
        raise ErrorDeConfiguracion("`fecha` debe ser un texto en ISO 8601, como `2026-11-30T09:00:00-03:00`.")
    else:
        fecha = fecha_recibida
    bytes_del_cuerpo = _bytes_del_cuerpo(cuerpo)
    if bytes_del_cuerpo is None:
        raise ErrorDeConfiguracion("El cuerpo es un texto que no se puede codificar en UTF-8: pase los bytes.")
    return {
        _CABECERA_FECHA: fecha,
        _CABECERA_FIRMA: _PREFIJO_FIRMA + _calcular_firma(clave, fecha, bytes_del_cuerpo),
    }


def _sin_anotacion(valor: object) -> object:
    """El valor como `object`, para validar en tiempo de ejecución lo que la anotación ya promete."""
    return valor


def _exigir_cuerpo_crudo(cuerpo: object, funcion: str) -> None:
    """Rechaza lo que no es un cuerpo crudo; un objeto ya parseado, con un mensaje que dice qué pasar."""
    if isinstance(cuerpo, (bytes, bytearray, memoryview, str)):
        return
    if isinstance(cuerpo, (dict, list)):
        raise ErrorDeConfiguracion(f"webhooks.{funcion}: el cuerpo ya viene parseado; " + _AYUDA_CUERPO)
    raise ErrorDeConfiguracion(f"webhooks.{funcion}: el cuerpo debe ser bytes o texto; " + _AYUDA_CUERPO)


def _bytes_del_cuerpo(cuerpo: bytes | bytearray | memoryview | str) -> bytes | None:
    """Los bytes que cubre la firma, o `None` si es un texto con un surrogate suelto (no se codifica en UTF-8)."""
    if not isinstance(cuerpo, str):
        return bytes(cuerpo)
    if _SURROGATE.search(cuerpo) is not None:
        return None
    return cuerpo.encode("utf-8")


def _clave(secreto: object, *, desde_opciones: object) -> bytes:
    """El secreto como clave del HMAC: texto no vacío, codificado en UTF-8. Nunca va en un mensaje."""
    if secreto is not None and not isinstance(secreto, str):
        raise ErrorDeConfiguracion("El secreto de los webhooks debe ser un texto.")
    if secreto is None or secreto == "":
        donde = (
            "el secreto que pasó está vacío"
            if desde_opciones is not None
            else f"páselo en `secreto=` o defina {_VARIABLE_DEL_SECRETO} en el entorno"
        )
        raise ErrorDeConfiguracion(f"Falta el secreto de los webhooks: {donde}.")
    if _SURROGATE.search(secreto) is not None:
        raise ErrorDeConfiguracion("El secreto de los webhooks no es un texto que se pueda codificar en UTF-8.")
    return secreto.encode("utf-8")


def _calcular_firma(clave: bytes, fecha: str, cuerpo: bytes) -> str:
    """HMAC-SHA256 de `fecha.cuerpo`, en hexadecimal en minúsculas."""
    firma = hmac.new(clave, digestmod=hashlib.sha256)
    firma.update(fecha.encode("utf-8", "surrogatepass") + b".")
    firma.update(cuerpo)
    return firma.hexdigest()


def _ahora_iso() -> str:
    ahora = datetime.now(timezone.utc)
    return ahora.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ahora.microsecond // 1000:03d}Z"


def _minusculas(texto: str) -> str:
    return texto.translate(_A_MINUSCULAS)


def _exigir_cabecera(cabeceras: CabecerasDeWebhook, nombre: str) -> str:
    """El valor de la cabecera, recortado; `ErrorDeFirma` si falta o está vacío."""
    falla = False
    valor: object = None
    try:
        valor = _buscar_cabecera(cabeceras, nombre)
    except Exception:  # noqa: BLE001 - lo ajeno se convierte en un error del SDK, afuera del except
        falla = True
    if falla:
        raise ErrorDeConfiguracion(
            "webhooks.verificar: no se pudieron leer las cabeceras; páselas como un `Mapping[str, str]`, por ejemplo "
            "`request.headers` o un `dict`."
        )
    if isinstance(valor, (list, tuple)):
        lista = cast("list[object] | tuple[object, ...]", valor)
        valor = lista[0] if lista else None
    texto = valor.strip(_BLANCO) if isinstance(valor, str) else ""
    if texto == "":
        raise ErrorDeFirma(f"Falta la cabecera {nombre}: la entrega no viene firmada por Enrolamiento.")
    return texto


def _buscar_cabecera(cabeceras: CabecerasDeWebhook, nombre: str) -> object:
    """Busca `nombre` sin distinguir mayúsculas y, si no está, su forma WSGI (`HTTP_X_ENROLAMIENTO_FECHA`).

    Primero con `get`, que en Django, Werkzeug y Starlette ya no distingue mayúsculas; después recorriendo `items()`
    (no la iteración: la de Werkzeug da pares, no claves).
    """
    directo: object = cabeceras.get(nombre)
    if directo is not None:
        return directo
    buscada = _minusculas(nombre)
    for par in cabeceras.items():
        clave = _sin_anotacion(par[0])
        if isinstance(clave, str) and _minusculas(clave) == buscada:
            return par[1]
    wsgi: object = cabeceras.get("HTTP_" + nombre.upper().replace("-", "_"))
    return wsgi


def _comprobar_fecha(fecha: str, tolerancia: int, ahora: int) -> None:
    instante = _instante(fecha)
    if instante is None:
        raise ErrorDeFirma(
            f"La cabecera {_CABECERA_FECHA} no es una fecha legible (texto de {len(fecha)} caracteres): se espera ISO "
            "8601 con desfase o `Z`, como `2026-11-30T09:00:00-03:00`, y una fecha del calendario."
        )
    diferencia = abs(ahora - instante)
    if not diferencia <= tolerancia:
        raise ErrorDeFirma(
            f"La cabecera {_CABECERA_FECHA} difiere {round(diferencia / 1000)} s del reloj de este servidor; la "
            f"tolerancia es de {round(tolerancia / 1000)} s. Si la entrega es reciente, revise que el reloj esté "
            "sincronizado (NTP); si no, puede ser una entrega repetida."
        )


def _instante(fecha: str) -> int | None:
    """La fecha en milisegundos desde 1970, o `None` si no tiene el formato o no es una fecha del calendario.

    Se rechazan el 31 de febrero, el 29 de febrero fuera de un año bisiesto, la hora 24 o 25, el minuto o segundo 60 y
    un desfase de 24 horas o más: una marca así es una firma mal formada. La fracción se trunca a milisegundos.
    """
    partes = _FORMATO_FECHA.fullmatch(fecha)
    if partes is None:
        return None
    anio, mes, dia, hora, minuto, segundo = (int(partes.group(i)) for i in range(1, 7))
    fraccion = partes.group(7) or ""
    signo, desfase_h, desfase_m = partes.group(8), partes.group(9), partes.group(10)
    if not 1 <= mes <= 12 or not 1 <= dia <= _dias_del_mes(anio, mes):
        return None
    if hora > 23 or minuto > 59 or segundo > 59:
        return None
    desfase = 0
    if signo is not None:
        horas, minutos = int(desfase_h), int(desfase_m)
        if horas > 23 or minutos > 59:
            return None
        desfase = (horas * 60 + minutos) * 60000 * (1 if signo == "+" else -1)
    milisegundos = int((fraccion[:3]).ljust(3, "0"))
    segundos = _dias_desde_1970(anio, mes, dia) * 86400 + hora * 3600 + minuto * 60 + segundo
    return segundos * 1000 + milisegundos - desfase


def _dias_del_mes(anio: int, mes: int) -> int:
    if mes == 2:
        return 29 if anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0) else 28
    return 30 if mes in (4, 6, 9, 11) else 31


def _dias_desde_1970(anio: int, mes: int, dia: int) -> int:
    """Días del calendario gregoriano proléptico desde el 1970-01-01 (el `days_from_civil` de Howard Hinnant)."""
    anio -= mes <= 2
    era = anio // 400
    del_era = anio - era * 400
    dia_del_anio = (153 * ((mes + 9) % 12) + 2) // 5 + dia - 1
    dia_de_la_era = del_era * 365 + del_era // 4 - del_era // 100 + dia_del_anio
    return era * 146097 + dia_de_la_era - 719468


def _leer_evento(cuerpo: bytes) -> dict[str, object]:
    valido, evento = _leer_json_de_webhook(cuerpo)
    if not valido:
        raise ErrorDeFirma("El cuerpo verificado no es JSON en UTF-8 válido.")
    if not isinstance(evento, dict) or not isinstance(cast("dict[str, object]", evento).get("evento"), str):
        raise ErrorDeFirma("El cuerpo verificado no es un evento: no es un objeto JSON con `evento` de texto.")
    # Un `evento` desconocido se devuelve igual: un evento nuevo de la API no debe romper a un SDK anterior.
    return cast("dict[str, object]", evento)


class _ConstanteNoJson(Exception):
    """`NaN`, `Infinity` o `-Infinity`: no son JSON (U5)."""


def _rechazar_constante(_nombre: str) -> object:
    raise _ConstanteNoJson


# TODO(integración): usar _nucleo.json_ (U1 a U5) cuando exista. Ojo: en un webhook lo mal formado invalida el cuerpo,
# no se reemplaza por U+FFFD como en una respuesta de la API: un byte que no es UTF-8 o un surrogate escapado sin pareja
# hacen que el cuerpo no sea válido.
def _leer_json_de_webhook(cuerpo: bytes) -> tuple[bool, object]:
    """Lee el cuerpo ya verificado: `(True, valor)` si es JSON válido, `(False, None)` si no.

    UTF-8 estricto (nunca se le pasan bytes a `json.loads`, que detecta UTF-16 por su cuenta); se quita un solo BOM
    inicial (U2: un segundo BOM queda y el cuerpo no es JSON); `NaN` e `Infinity` no son JSON y con una clave repetida
    gana la última (U5); un surrogate escapado sin pareja, en una clave o en un texto, invalida el cuerpo (U3).
    """
    try:
        texto = cuerpo.decode("utf-8")
    except UnicodeDecodeError:
        return False, None
    if texto.startswith("﻿"):
        texto = texto[1:]
    try:
        valor: object = json.loads(texto, parse_constant=_rechazar_constante)
    except (ValueError, RecursionError, _ConstanteNoJson):
        return False, None
    if _tiene_surrogate_suelto(valor):
        return False, None
    return True, valor


def _tiene_surrogate_suelto(valor: object) -> bool:
    """Recorre claves y valores sin recursión: `json.loads` deja los `\\uD800` sin pareja como surrogates sueltos."""
    pendientes: list[object] = [valor]
    while pendientes:
        actual = pendientes.pop()
        if isinstance(actual, str):
            if _SURROGATE.search(actual) is not None:
                return True
        elif isinstance(actual, dict):
            for clave, interior in cast("dict[str, object]", actual).items():
                if _SURROGATE.search(clave) is not None:
                    return True
                pendientes.append(interior)
        elif isinstance(actual, list):
            pendientes.extend(cast("list[object]", actual))
    return False
