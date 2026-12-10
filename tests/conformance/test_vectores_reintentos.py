"""`vectors/reintentos.json` (guía 4, formato 3), por la API pública: la secuencia de respuestas simuladas da los
`intentos`, el error final (`lanza`), el valor devuelto (`datos`) o «sin datos» (`sinDatos`: `None`). Las esperas no
esperan (`dormir` sustituido) y el azar está fijo en 0,5."""

from __future__ import annotations

from typing import cast

import pytest
from llamada import llamar, respuesta_simulada
from vectores import Caso, cargar

_CASOS = cargar("reintentos")
_OPCIONES = {"maxReintentos": "max_reintentos", "esperaMaximaMs": "espera_maxima_ms", "timeoutMs": "timeout_ms"}


def test_hay_casos() -> None:
    assert len(_CASOS) > 40


@pytest.mark.parametrize("caso", _CASOS, ids=[c.nombre for c in _CASOS])
def test_reintentos(caso: Caso) -> None:
    crudas = cast("list[dict[str, object]]", caso.entrada["respuestas"])
    opciones = cast("dict[str, object]", caso.entrada.get("opcionesDelCliente", {}))
    resultado = llamar(
        caso.entrada,
        [respuesta_simulada(r) for r in crudas],
        ambiente=0,
        opciones_del_cliente={_OPCIONES[k]: v for k, v in opciones.items()},
    )
    esperado = caso.esperado

    assert len(resultado.pedidos) == esperado["intentos"]
    if "lanza" in esperado:
        assert resultado.error is not None, f"No lanzó {esperado['lanza']}."
        assert type(resultado.error).__name__ == esperado["lanza"], str(resultado.error)
        assert resultado.error.__cause__ is None
        assert resultado.error.__context__ is None
        return
    assert resultado.error is None, f"{type(resultado.error).__name__}: {resultado.error}"
    if "datos" in esperado:
        assert resultado.datos == esperado["datos"]
    if "sinDatos" in esperado:
        assert resultado.datos is None
