"""`vectors/reintentos.json` (guía 4): la secuencia de respuestas simuladas da los `intentos`, el error final
(`lanza`) y, en el formato 2, el valor devuelto (`datos`).

Mientras el cliente no exista, el caso corre un ciclo mínimo con las mismas piezas que usará el cliente: el
clasificador, la lectura del 2xx y `espera_antes_de_reintentar`, sin esperar y con el azar fijo en 0,5. Las opciones
del cliente por omisión son las de la guía 4: `max_reintentos` 2 y `espera_maxima_ms` 30000.
"""

from __future__ import annotations

from typing import cast

import pytest
from vectores import Caso, cabeceras, cargar, cuerpo, operaciones

from enrolamiento import ErrorDeApi, ErrorDeConexion
from enrolamiento._nucleo.clasificador import clasificar, error_2xx_no_json
from enrolamiento._nucleo.json_ import leer_cuerpo_2xx
from enrolamiento._nucleo.operacion import Operacion
from enrolamiento._nucleo.reintentos import espera_antes_de_reintentar

_CASOS = cargar("reintentos")
_OPERACIONES = operaciones()
_OPCIONES_CONOCIDAS = {"maxReintentos", "esperaMaximaMs"}


def _llamar(
    op: Operacion, respuestas: list[dict[str, object]], max_reintentos: int, espera_maxima_ms: int
) -> tuple[int, list[int], object, ErrorDeApi | ErrorDeConexion | None]:
    """Intentos, esperas, datos y el error final."""
    esperas: list[int] = []
    intento = 0
    while True:
        intento += 1
        respuesta = respuestas[intento - 1]
        error: ErrorDeApi | ErrorDeConexion
        if respuesta.get("red") is True:
            error = ErrorDeConexion(operacion=op.id, tiempo_agotado=False)
        else:
            status = cast("int", respuesta["status"])
            if 200 <= status <= 299:
                lectura = leer_cuerpo_2xx(cuerpo(respuesta))
                if lectura.tipo == "no_json":
                    # Nunca se reintenta: se lanza tras un solo pedido.
                    no_json = error_2xx_no_json(
                        operacion=op.id, status=status, cabeceras=cabeceras(respuesta), texto=lectura.texto
                    )
                    return intento, esperas, None, no_json
                return intento, esperas, lectura.datos, None
            error = clasificar(operacion=op.id, status=status, cabeceras=cabeceras(respuesta), cuerpo=cuerpo(respuesta))
        espera = espera_antes_de_reintentar(
            operacion=op,
            resultado=error,
            intento=intento,
            max_reintentos=max_reintentos,
            espera_maxima_ms=espera_maxima_ms,
            azar=lambda: 0.5,
        )
        if espera is None:
            return intento, esperas, None, error
        esperas.append(espera)


def test_hay_casos() -> None:
    assert len(_CASOS) > 40


@pytest.mark.parametrize("caso", _CASOS, ids=[c.nombre for c in _CASOS])
def test_reintentos(caso: Caso) -> None:
    op = _OPERACIONES[cast("str", caso.entrada["operacion"])]
    opciones = cast("dict[str, int] | None", caso.entrada.get("opcionesDelCliente")) or {}
    assert set(opciones) <= _OPCIONES_CONOCIDAS, f"opciones del cliente desconocidas: {set(opciones)}"
    respuestas = cast("list[dict[str, object]]", caso.entrada["respuestas"])

    intentos, esperas, datos, error = _llamar(
        op, respuestas, opciones.get("maxReintentos", 2), opciones.get("esperaMaximaMs", 30000)
    )

    assert intentos == caso.esperado["intentos"]
    assert len(esperas) == intentos - 1
    if "lanza" in caso.esperado:
        assert error is not None, f"No lanzó {caso.esperado['lanza']}."
        assert type(error).__name__ == caso.esperado["lanza"], str(error)
    else:
        assert error is None, f"{type(error).__name__}: {error}"
    if "datos" in caso.esperado:
        assert datos == caso.esperado["datos"]
