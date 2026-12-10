"""`vectors/errores.json` (guía 5), por la API pública: el transporte simulado devuelve la respuesta, la llamada va con
`max_reintentos=0` y lanza el error de la clase, la jerarquía y los campos esperados. El cuerpo del error no se compara
(README de sdk-conformance). Un 2xx también es un caso de error si su cuerpo no es JSON."""

from __future__ import annotations

from typing import cast

import pytest
from llamada import llamar, respuesta_simulada
from vectores import Caso, cargar

from enrolamiento import EnrolamientoError, ErrorDeApi

_CASOS = cargar("errores")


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
    respuesta = respuesta_simulada(cast("dict[str, object]", caso.entrada["respuesta"]))
    resultado = llamar(caso.entrada, [respuesta], ambiente=0, opciones_de_llamada={"max_reintentos": 0})
    error = resultado.error
    esperado = caso.esperado

    assert len(resultado.pedidos) == 1
    assert isinstance(error, ErrorDeApi), f"No lanzó un ErrorDeApi: {error!r}"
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
