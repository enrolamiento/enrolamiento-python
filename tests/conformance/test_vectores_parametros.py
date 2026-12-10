"""`vectors/ambiente.json` (guía 2) y `vectors/parametros.json` (guía 3, formato 2), por la API pública: el cliente con
un transporte simulado que responde `200 {}`, y el pedido que salió (o el error, sin ningún pedido)."""

from __future__ import annotations

import json
import re
from typing import cast

import pytest
from llamada import Resultado, llamar
from vectores import Caso, cargar

from enrolamiento import VERSION, EnrolamientoError, ErrorDeConfiguracion
from enrolamiento.transporte import Respuesta

_CASOS = [("ambiente", c) for c in cargar("ambiente")] + [("parametros", c) for c in cargar("parametros")]
_OK = Respuesta(status=200, cabeceras={"content-type": "application/json"}, cuerpo=b"{}")
_SUGERENCIA = re.compile(r"¿quiso decir `([^`]+)`\?")


def _correr(caso: Caso) -> Resultado:
    entrada = caso.entrada
    del_cliente = cast("dict[str, object] | None", entrada.get("opcionesDelCliente"))
    de_la_llamada = cast("dict[str, object] | None", entrada.get("opcionesDeLlamada"))
    return llamar(
        entrada,
        [_OK],
        ambiente=entrada["ambienteDelCliente"],
        opciones_del_cliente=None if del_cliente is None else {"cabeceras": del_cliente["cabeceras"]},
        opciones_de_llamada=None if de_la_llamada is None else {"cabeceras": de_la_llamada["cabeceras"]},
    )


def _sin_valores(mensaje: str, valores: dict[str, object]) -> None:
    """Decisión 6: el mensaje no contiene, como palabra, ningún valor de texto de 4 caracteres o más."""
    for valor in valores.values():
        if not isinstance(valor, str) or len(valor) < 4:
            continue
        como_palabra = re.compile(r"(?<![\w-])" + re.escape(valor) + r"(?![\w-])")
        assert como_palabra.search(mensaje) is None, "el mensaje repite el valor de un parámetro"


def test_hay_casos() -> None:
    assert len(_CASOS) > 60


@pytest.mark.parametrize(("archivo", "caso"), _CASOS, ids=[f"{a}: {c.nombre}" for a, c in _CASOS])
def test_el_vector(archivo: str, caso: Caso) -> None:
    del archivo
    esperado = caso.esperado
    resultado = _correr(caso)

    if esperado["envia"] is True:
        assert resultado.error is None, f"{type(resultado.error).__name__}: {resultado.error}"
        assert len(resultado.pedidos) == 1
        pedido = resultado.pedidos[0]
        assert pedido.metodo == esperado["metodoHttp"]
        assert pedido.ruta == esperado["ruta"]
        assert pedido.query() == esperado["query"]
        assert (None if pedido.cuerpo is None else json.loads(pedido.cuerpo)) == esperado["cuerpo"]
        x = {n.lower(): v for n, v in pedido.cabeceras if n.lower().startswith("x-")}
        assert x == esperado.get("cabeceras", {})
        if "queryCodificada" in esperado:
            assert pedido.query_codificada() == esperado["queryCodificada"]
        if "userAgentDelIntegrador" in esperado:
            agregado = esperado["userAgentDelIntegrador"]
            propio = f"enrolamiento-python/{VERSION}"
            assert pedido.cabecera("User-Agent") == (propio if agregado is None else f"{propio} {agregado}")
        else:
            assert pedido.cabecera("User-Agent") == f"enrolamiento-python/{VERSION}"
        return

    assert resultado.pedidos == []
    error = resultado.error
    assert isinstance(error, ErrorDeConfiguracion)
    assert type(error).__name__ == esperado["error"]
    assert isinstance(error, EnrolamientoError)
    assert error.__cause__ is None
    assert error.__context__ is None
    mensaje = str(error)
    _sin_valores(mensaje, cast("dict[str, object]", caso.entrada["params"]))
    for clave in ("opcionesDelCliente", "opcionesDeLlamada"):
        opciones = cast("dict[str, dict[str, object]] | None", caso.entrada.get(clave))
        _sin_valores(mensaje, {} if opciones is None else opciones["cabeceras"])
    if "sugerencia" in esperado:
        sugerencia = esperado["sugerencia"]
        assert _SUGERENCIA.findall(mensaje) == ([] if sugerencia is None else [sugerencia])
