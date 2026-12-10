"""El armado de un pedido, en el orden de Node y .NET: claves desconocidas, `ambiente`, ruta, requeridos, query,
cuerpo, cabeceras, URL y tiempos. Como `Interno/Pedido.php` del SDK de PHP, con las reglas de `vectors-v4` (guías 3
y 11): la query y la ruta codificadas como en Node, `None` como ausente fuera del cuerpo y el `User-Agent` del
integrador detrás del del SDK.

Todo lo que no sirve lanza `Rechazo` (interna); quien llama lo convierte en `ErrorDeConfiguracion` fuera del
`except`. Nada de aquí toca la red, ni lee el entorno, ni lleva `Authorization`: la agrega el ejecutor justo antes de
enviar.
"""

from __future__ import annotations

import contextlib
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Final

from enrolamiento._nucleo import validacion
from enrolamiento._nucleo.clasificador import minusculas_ascii
from enrolamiento._nucleo.operacion import Operacion
from enrolamiento._nucleo.utf8 import tiene_surrogates
from enrolamiento._nucleo.validacion import Rechazo
from enrolamiento._version import VERSION

__all__ = [
    "OPCIONES_DE_LLAMADA",
    "USER_AGENT",
    "Pedido",
    "armar",
    "codificar_query",
    "codificar_ruta",
    "como_texto",
    "rechazar_desconocidas",
]

USER_AGENT: Final = f"enrolamiento-python/{VERSION}"
"""El `User-Agent` del SDK (guía 11). Va siempre primero; el del integrador, detrás."""

OPCIONES_DE_LLAMADA: Final = ("timeout_ms", "max_reintentos", "cabeceras")
"""Las opciones de cada llamada (guía 1), en el orden en que las nombra un mensaje."""

_ALFANUMERICOS: Final = frozenset(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789")
_SIN_CODIFICAR_EN_RUTA: Final = _ALFANUMERICOS | frozenset(b"-_.!~*'()")
"""Lo que `encodeURIComponent` deja como está."""
_SIN_CODIFICAR_EN_QUERY: Final = _ALFANUMERICOS | frozenset(b"*-._")
"""Lo que `URLSearchParams` de Node deja como está (el espacio va como `+`)."""
_HEXADECIMAL: Final = "0123456789ABCDEF"
_BLANCO_DEL_USER_AGENT: Final = " \t"


@dataclass(frozen=True, slots=True)
class Pedido:
    """Un pedido armado, sin `Authorization`: se arma una vez y sirve para cada intento. La URL y el cuerpo traen
    los valores de los parámetros, así que no se muestran."""

    metodo: str
    url: str = field(repr=False)
    cabeceras: tuple[tuple[str, str], ...] = field(repr=False)
    cuerpo: bytes | None = field(repr=False)
    timeout_ms: int
    max_reintentos: int


def rechazar_desconocidas(op: Operacion, params: Mapping[str, object], opciones: object) -> None:
    """Las opciones de la llamada que no existen y las claves de `params` que la operación no recibe (guía 3). Una
    errata (`Ambiente`, `ambiete`) no puede ir al cuerpo ni perderse: sin `ambiente` la API opera en producción. Un
    `None` no la salva (Python no tiene `undefined`)."""
    if opciones is not None:
        if not isinstance(opciones, Mapping):
            raise Rechazo(
                f"{op.id}: `opciones` va en un dict con `timeout_ms`, `max_reintentos` o `cabeceras`; se recibió "
                f"{validacion.describir(opciones)}."
            )
        validacion.rechazar_opciones_desconocidas(
            op.id,
            " de la llamada",
            (str(nombre) for nombre in opciones),  # pyright: ignore[reportUnknownVariableType, reportUnknownArgumentType]
            OPCIONES_DE_LLAMADA,
        )
    conocidas = _conocidas(op)
    desconocidas = [nombre for nombre in params if nombre not in conocidas]
    if desconocidas:
        raise Rechazo(
            f"{op.id}: la operación no recibe {validacion.lista_de_desconocidas(desconocidas, conocidas)}. No se envió "
            "nada: los nombres distinguen mayúsculas y minúsculas."
        )


def armar(
    op: Operacion,
    params: Mapping[str, object],
    opciones: Mapping[str, object] | None,
    *,
    ambiente_del_cliente: int | None,
    url_base: str,
    cabeceras_del_cliente: Iterable[tuple[str, str]],
    timeout_ms: int,
    max_reintentos: int,
) -> Pedido:
    """El pedido de `op`, ya validado. `params` y `opciones` ya pasaron por `rechazar_desconocidas`; lo del cliente
    llega validado."""
    ambiente = None if op.ambiente == "no" else _ambiente(op, params, ambiente_del_cliente)
    ruta = _ruta(op, params, ambiente)
    _exigir_requeridos(op, params)
    query = _query(op, params, ambiente)
    cuerpo = _cuerpo(op, params)
    de_la_llamada = (
        []
        if opciones is None or opciones.get("cabeceras") is None
        else validacion.cabeceras(op.id, opciones.get("cabeceras"))
    )
    cabeceras = _cabeceras(op, params, cabeceras_del_cliente, de_la_llamada, con_cuerpo=cuerpo is not None)
    if opciones is not None and opciones.get("timeout_ms") is not None:
        timeout_ms = validacion.entero(
            op.id, "timeout_ms", opciones.get("timeout_ms"), 1, validacion.MILISEGUNDOS_MAXIMOS
        )
    if opciones is not None and opciones.get("max_reintentos") is not None:
        max_reintentos = validacion.entero(
            op.id, "max_reintentos", opciones.get("max_reintentos"), 0, validacion.REINTENTOS_MAXIMOS
        )
    return Pedido(
        metodo=op.metodo,
        url=url_base + ruta + ("" if query == "" else "?" + query),
        cabeceras=cabeceras,
        cuerpo=cuerpo,
        timeout_ms=timeout_ms,
        max_reintentos=max_reintentos,
    )


def _conocidas(op: Operacion) -> list[str]:
    conocidas = [*op.en_ruta, *op.en_query, *op.en_cabecera]
    if op.cuerpo == "plano":
        conocidas.extend(op.en_cuerpo)
    conocidas = [nombre for nombre in conocidas if nombre != "ambiente"]
    if op.ambiente != "no":
        conocidas.append("ambiente")
    return list(dict.fromkeys(conocidas))


def _ambiente(op: Operacion, params: Mapping[str, object], del_cliente: int | None) -> int:
    """El de la llamada o, si falta o es `None`, el del cliente (guía 2). Sin ninguno, no se envía: la API operaría en
    producción."""
    valor = params.get("ambiente")
    if valor is not None:
        return validacion.ambiente(op.id, valor)
    if del_cliente is not None:
        return del_cliente
    raise Rechazo(
        f"{op.id}: falta `ambiente`. Sin él la API opera en producción. Defínalo al crear el cliente "
        "(`ClienteEnrolamiento(ambiente=0)`; 0 = homologación, 1 = producción) o páselo en la llamada. No se envió "
        "nada."
    )


def _ruta(op: Operacion, params: Mapping[str, object], ambiente: int | None) -> str:
    ruta = op.ruta
    if op.ambiente == "ruta":
        ruta = ruta.replace("{ambiente}", str(ambiente))
    for nombre in op.en_ruta:
        if nombre == "ambiente" and op.ambiente == "ruta":
            continue
        valor = params.get(nombre)
        if valor is None or valor == "":
            raise Rechazo(f"{op.id}: falta el parámetro de ruta `{nombre}`. No se envió nada.")
        texto = como_texto(op, nombre, valor)
        # `.` y `..` no se codifican, y cambiarían el endpoint.
        if texto in (".", ".."):
            raise Rechazo(f'{op.id}: el parámetro de ruta `{nombre}` no puede ser "." ni "..". No se envió nada.')
        ruta = ruta.replace("{" + nombre + "}", codificar_ruta(op, nombre, texto))
    return ruta


def _exigir_requeridos(op: Operacion, params: Mapping[str, object]) -> None:
    """Los parámetros que el contrato exige, fuera de la ruta (ya revisada): `None` y `""` cuentan como faltantes."""
    for nombre, parametro in op.parametros.items():
        if not parametro.requerido or nombre == "ambiente" or nombre in op.en_ruta:
            continue
        valor = params.get(nombre)
        if valor is None or valor == "":
            raise Rechazo(f"{op.id}: falta el parámetro `{nombre}`, que es obligatorio. No se envió nada.")


def _query(op: Operacion, params: Mapping[str, object], ambiente: int | None) -> str:
    """La query como `URLSearchParams` de Node. `None` es un parámetro ausente."""
    pares: dict[str, str] = {}
    for nombre in op.en_query:
        if nombre == "ambiente" and op.ambiente == "query":
            continue
        valor = params.get(nombre)
        if valor is None:
            continue
        pares[nombre] = como_texto(op, nombre, valor)
    if op.ambiente == "query" and ambiente is not None:
        pares["ambiente"] = str(ambiente)
    pares.update(op.query_fija)
    return "&".join(
        codificar_query(op, nombre, nombre) + "=" + codificar_query(op, nombre, valor)
        for nombre, valor in pares.items()
    )


def _cuerpo(op: Operacion, params: Mapping[str, object]) -> bytes | None:
    """El cuerpo JSON: las propiedades de `en_cuerpo` que vienen en `params`, en el orden en que vinieron (`None` va
    como `null`); `{}` si no viene ninguna. `None` si la operación no lleva cuerpo."""
    if op.cuerpo != "plano":
        return None
    propiedades = {nombre: valor for nombre, valor in params.items() if nombre in op.en_cuerpo}
    texto: str | None = None
    # El mensaje original nombra el tipo o el valor: no se copia. Se lanza afuera.
    with contextlib.suppress(TypeError, ValueError, RecursionError):
        texto = json.dumps(propiedades, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
    if texto is None:
        raise Rechazo(
            f"{op.id}: no se pudo convertir el cuerpo del pedido a JSON y no se envió nada. Revise que los valores "
            "sean textos, números finitos (ni NaN ni infinito), booleanos, None, listas o dicts."
        )
    if tiene_surrogates(texto):
        raise Rechazo(_SURROGATE_SUELTO.format(op=op.id))
    return texto.encode("utf-8")


_SURROGATE_SUELTO: Final = (
    "{op}: un texto de los parámetros trae un carácter que no se puede codificar en UTF-8 (un surrogate suelto, "
    "U+D800 a U+DFFF), y no se envió nada. Suele venir de leer bytes con errors='surrogateescape': decodifique el "
    "texto como UTF-8."
)


def _cabeceras(
    op: Operacion,
    params: Mapping[str, object],
    del_cliente: Iterable[tuple[str, str]],
    de_la_llamada: Iterable[tuple[str, str]],
    *,
    con_cuerpo: bool,
) -> tuple[tuple[str, str], ...]:
    """`Accept`, las `cabeceras` del cliente y luego las de la llamada (sin distinguir mayúsculas: la última gana),
    las de los parámetros, el `User-Agent` y `Content-Type` si hay cuerpo. Una `Authorization` de las opciones se
    descarta: la pone el ejecutor. El `User-Agent` de las opciones va detrás del del SDK (guía 11)."""
    por_minuscula: dict[str, tuple[str, str]] = {"accept": ("Accept", "application/json")}
    del_integrador: str | None = None
    for extra in (del_cliente, de_la_llamada):
        for nombre, valor in extra:
            clave = minusculas_ascii(nombre)
            if clave == "user-agent":
                del_integrador = valor
            elif clave != "authorization":
                por_minuscula[clave] = (nombre, valor)
    for nombre, cabecera in op.en_cabecera.items():
        del_parametro = params.get(nombre)
        if del_parametro is None:
            continue
        texto = validacion.valor_de_cabecera(op.id, f"`{nombre}` (va en una cabecera)", del_parametro)
        por_minuscula[minusculas_ascii(cabecera)] = (cabecera, texto)
    agregado = "" if del_integrador is None else del_integrador.strip(_BLANCO_DEL_USER_AGENT)
    por_minuscula["user-agent"] = ("User-Agent", USER_AGENT if agregado == "" else USER_AGENT + " " + agregado)
    if con_cuerpo:
        por_minuscula["content-type"] = ("Content-Type", "application/json")
    return tuple(por_minuscula.values())


def como_texto(op: Operacion, nombre: str, valor: object) -> str:
    """Un parámetro de ruta o de query como texto, como `String()` de JavaScript (guía 3): un booleano es `true` o
    `false`; un número entero, sin parte decimal ni exponente. Solo textos, enteros, números finitos y booleanos."""
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, int):
        return str(int(valor))
    if isinstance(valor, float) and math.isfinite(valor):
        return numero_como_en_javascript(float(valor))
    if isinstance(valor, str):
        return str.__str__(valor)
    raise Rechazo(
        f"{op.id}: el parámetro `{nombre}` debe ser un texto, un número finito o un booleano; se recibió "
        f"{validacion.describir(valor)}."
    )


def numero_como_en_javascript(numero: float) -> str:
    """`Number.prototype.toString()` de ECMAScript para un número finito: los dígitos más cortos que vuelven al mismo
    `float` (los de `repr`), sin `.0`, con exponente solo desde 1e21 o por debajo de 1e-6."""
    if numero == 0:
        return "0"
    if numero < 0:
        return "-" + numero_como_en_javascript(-numero)
    mantisa, _, exponente = repr(numero).partition("e")
    entera, _, fraccion = mantisa.partition(".")
    digitos = entera + fraccion
    n = len(entera) + (int(exponente) if exponente else 0)
    ceros = len(digitos) - len(digitos.lstrip("0"))
    digitos = digitos[ceros:].rstrip("0")
    n -= ceros
    k = len(digitos)
    if k <= n <= 21:
        return digitos + "0" * (n - k)
    if 0 < n <= 21:
        return digitos[:n] + "." + digitos[n:]
    if -6 < n <= 0:
        return "0." + "0" * -n + digitos
    e = n - 1
    signo = "+" if e >= 0 else "-"
    cabeza = digitos if k == 1 else digitos[0] + "." + digitos[1:]
    return f"{cabeza}e{signo}{abs(e)}"


def codificar_ruta(op: Operacion, nombre: str, texto: str) -> str:
    """Como `encodeURIComponent`: quedan las letras y los dígitos ASCII y `-_.!~*'()`; el resto, como los `%XX` de
    sus bytes UTF-8, en mayúsculas."""
    return _codificar(op, nombre, texto, _SIN_CODIFICAR_EN_RUTA, espacio_como_mas=False)


def codificar_query(op: Operacion, nombre: str, texto: str) -> str:
    """Como `URLSearchParams` de Node: quedan las letras y los dígitos ASCII y `*-._`; el espacio va como `+`; el
    resto, como los `%XX` de sus bytes UTF-8, en mayúsculas (`~` es `%7E`)."""
    return _codificar(op, nombre, texto, _SIN_CODIFICAR_EN_QUERY, espacio_como_mas=True)


def _codificar(op: Operacion, nombre: str, texto: str, sin_codificar: frozenset[int], *, espacio_como_mas: bool) -> str:
    if tiene_surrogates(texto):
        raise Rechazo(_SURROGATE_SUELTO.format(op=op.id) + f" (el parámetro `{nombre}`)")
    partes: list[str] = []
    for byte in texto.encode("utf-8"):
        if byte in sin_codificar:
            partes.append(chr(byte))
        elif byte == 0x20 and espacio_como_mas:
            partes.append("+")
        else:
            partes.append("%" + _HEXADECIMAL[byte >> 4] + _HEXADECIMAL[byte & 0xF])
    return "".join(partes)
