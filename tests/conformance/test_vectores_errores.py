"""`vectors/errores.json` (guía 5): la respuesta simulada da el error de la clase, la jerarquía y los campos
esperados. El cuerpo del error no se compara (README de sdk-conformance).

Mientras el cliente no exista, el caso recorre el mismo camino que recorrerá el cliente con `max_reintentos=0`: un 2xx
se lee con `leer_cuerpo_2xx` (y su «2xx no JSON» es el error), y lo demás se clasifica.
"""

from __future__ import annotations

from typing import cast

import pytest
from vectores import Caso, cabeceras, cargar, cuerpo

from enrolamiento import EnrolamientoError, ErrorDeApi
from enrolamiento._nucleo.clasificador import clasificar, error_2xx_no_json
from enrolamiento._nucleo.json_ import leer_cuerpo_2xx

_CASOS = cargar("errores")


def _error_de(operacion: str, respuesta: dict[str, object]) -> ErrorDeApi | None:
    status = cast("int", respuesta["status"])
    if 200 <= status <= 299:
        lectura = leer_cuerpo_2xx(cuerpo(respuesta))
        if lectura.tipo != "no_json":
            return None
        return error_2xx_no_json(
            operacion=operacion, status=status, cabeceras=cabeceras(respuesta), texto=lectura.texto
        )
    return clasificar(operacion=operacion, status=status, cabeceras=cabeceras(respuesta), cuerpo=cuerpo(respuesta))


def _jerarquia(error: BaseException) -> list[str]:
    clases: list[str] = []
    for clase in type(error).__mro__:
        clases.append(clase.__name__)
        if clase is EnrolamientoError:
            break
    return clases


def test_hay_casos() -> None:
    assert len(_CASOS) > 50


@pytest.mark.parametrize("caso", _CASOS, ids=[c.nombre for c in _CASOS])
def test_error(caso: Caso) -> None:
    error = _error_de(cast("str", caso.entrada["operacion"]), cast("dict[str, object]", caso.entrada["respuesta"]))
    esperado = caso.esperado

    assert error is not None, "No lanzó un ErrorDeApi."
    assert type(error).__name__ == esperado["clase"]
    assert _jerarquia(error) == esperado["jerarquia"]
    assert error.status == esperado["status"]
    assert error.codigo == esperado["codigo"]
    assert error.subcodigo == esperado["subcodigo"]
    assert error.mensaje == esperado["mensaje"]
    assert error.reintentable == esperado["reintentable"]
    assert error.operacion == esperado["operacion"]
    assert error.url_de_ayuda == esperado["urlDeAyuda"]
    assert error.__cause__ is None
    assert error.__context__ is None
