"""La política de reintentos de la guía 4, regla a regla como `Reintentos.php`: según `x-idempotente` y
`x-reintentable` del contrato, la primera regla que calza decide.

Una función pura: el azar entra como argumento y no duerme. Quien llama espera lo que devuelve y repite el pedido.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable
from typing import Final

from enrolamiento._errores import ErrorDeApi, ErrorDeConexion, ErrorDeLimite, ErrorDeTiempoAgotado
from enrolamiento._nucleo.clasificador import recortar
from enrolamiento._nucleo.operacion import Operacion
from enrolamiento.transporte import FallaDeRed

__all__ = ["espera_antes_de_reintentar", "retry_after_ms"]

AZAR_DEL_LIMITE_MS: Final = 10000
"""Lo que se suma, al azar, a la espera de un `ErrorDeLimite`."""
RETROCESO_BASE_MS: Final = 500
RETROCESO_TOPE_MS: Final = 8000

_SEGUNDOS: Final = re.compile("[0-9]+", re.ASCII)
_DIGITOS_MAXIMOS: Final = 15
"""Más dígitos que estos (sin los ceros de la izquierda) son más de 30 000 años: la espera no se cumple nunca."""


def espera_antes_de_reintentar(
    *,
    operacion: Operacion,
    resultado: ErrorDeApi | ErrorDeConexion | FallaDeRed,
    intento: int,
    max_reintentos: int,
    espera_maxima_ms: int,
    azar: Callable[[], float],
) -> int | None:
    """Cuántos milisegundos esperar antes de repetir `operacion` tras `resultado`, o `None` si no se repite.

    `resultado` es el error clasificado de una respuesta, o la falla de red (`FallaDeRed` del transporte, o el
    `ErrorDeConexion` que el SDK hizo con ella). `intento` es el número del intento que falló (1 = el primero). Nunca
    reintenta si `intento > max_reintentos` ni si la espera supera `espera_maxima_ms`. `azar` da un número en [0, 1).

    Un 2xx nunca se reintenta: el error del «2xx no JSON» lanza tras un solo pedido, diga lo que diga el contrato.
    """
    espera_ms = _espera_segun_la_regla(operacion, resultado, intento, azar)
    if espera_ms is None or intento > max_reintentos or not espera_ms <= espera_maxima_ms:
        return None
    # Media hacia arriba, como `round()` de PHP con un número positivo: `round()` de Python redondea al par.
    return math.floor(espera_ms + 0.5)


def _espera_segun_la_regla(  # noqa: PLR0911 — un return por regla de la guía 4, en su orden
    op: Operacion,
    resultado: ErrorDeApi | ErrorDeConexion | FallaDeRed,
    intento: int,
    azar: Callable[[], float],
) -> float | None:
    """La espera que pide la primera regla que calza, o `None` si esa regla dice que no se reintenta."""
    # Regla 1. Sin respuesta, o la capa de entrada cortó (504 sin código): el pedido pudo ejecutarse. Solo se repite
    # lo idempotente. `pudo_enviarse` no cambia la decisión: la guía no la distingue.
    if isinstance(resultado, (FallaDeRed, ErrorDeConexion, ErrorDeTiempoAgotado)):
        return _retroceso(intento, azar) if op.idempotente else None
    # Un 2xx (el «2xx no JSON»): la operación pudo realizarse. Nunca.
    if 200 <= resultado.status <= 299:
        return None
    # Regla 2. El límite de pedidos (409 sin código) rechaza antes de ejecutar: repetir es seguro en cualquier
    # operación.
    if isinstance(resultado, ErrorDeLimite):
        return resultado.reintentar_en_ms + AZAR_DEL_LIMITE_MS * azar()

    codigo = resultado.codigo
    reintentable = op.reintentable
    # Regla 3.
    if codigo is not None and (codigo in reintentable.nunca or codigo in reintentable.manual):
        return None
    # Regla 4. El "409" de `automatico` es el límite de pedidos, que no trae código: un 409 con código lo decide su
    # código.
    por_status = (
        not (resultado.status == 409 and codigo is not None) and str(resultado.status) in reintentable.automatico
    )
    if (codigo is not None and codigo in reintentable.automatico) or por_status:
        return _segun_retry_after(resultado, intento, azar)
    # Regla 5. Un código que la operación no lista: decide `X-Reintentable`, y solo si repetir es seguro.
    if codigo is not None and resultado.reintentable == "si" and op.idempotente:
        return _segun_retry_after(resultado, intento, azar)
    # Regla 6.
    return None


def _segun_retry_after(error: ErrorDeApi, intento: int, azar: Callable[[], float]) -> float:
    pedida = retry_after_ms(error.cabeceras.get("retry-after"))
    return _retroceso(intento, azar) if pedida is None else pedida


def _retroceso(intento: int, azar: Callable[[], float]) -> float:
    """`500 · 2^(intento − 1)` ms con tope de 8000, por un factor al azar entre 0,75 y 1,25."""
    base = min(RETROCESO_BASE_MS * (1 << min(max(intento - 1, 0), 30)), RETROCESO_TOPE_MS)
    return base * (0.75 + 0.5 * azar())


def retry_after_ms(valor: str | None) -> float | None:
    """`Retry-After` en milisegundos si trae segundos enteros no negativos, en dígitos ASCII y con el blanco de la
    guía alrededor; si no (una fecha HTTP, un decimal, un negativo, dígitos de otra escritura), `None`. Un número
    enorme da `math.inf`, que supera toda `espera_maxima_ms`: `int()` no se llama sobre más dígitos de los que acepta.
    """
    if valor is None:
        return None
    recortado = recortar(valor)
    if _SEGUNDOS.fullmatch(recortado) is None:
        return None
    significativos = recortado.lstrip("0")
    if len(significativos) > _DIGITOS_MAXIMOS:
        return math.inf
    return float(int(significativos or "0")) * 1000
