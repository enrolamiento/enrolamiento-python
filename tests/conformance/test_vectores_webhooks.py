"""`vectors/webhooks.json` de sdk-conformance (guía 7), por la API pública.

Los vectores se leen con `vectores.py`, de la carpeta que diga `ENROLAMIENTO_VECTORES`. Si la variable falta, la
carpeta no tiene `webhooks.json` o el archivo trae una forma que este ejecutor no conoce, la prueba **falla**: no se
saltea. Desde `vectors-v4`: la firma sobre los bytes crudos con BOM, lo mal formado rechazado y la fecha del calendario.
"""

from __future__ import annotations

import base64
import binascii
from typing import cast

import pytest
from vectores import Caso, cargar

from enrolamiento import ErrorDeFirma, webhooks

_CASOS = cargar("webhooks")


def test_hay_casos() -> None:
    assert len(_CASOS) > 30


@pytest.mark.parametrize("caso", _CASOS, ids=[c.nombre for c in _CASOS])
def test_el_vector(caso: Caso) -> None:
    entrada = caso.entrada
    esperado = caso.esperado
    try:
        cuerpo = base64.b64decode(cast("str", entrada["cuerpoBase64"]), validate=True)
    except binascii.Error:
        pytest.fail("cuerpoBase64 no es base64 válido")
    cabeceras = cast("dict[str, str]", entrada["cabeceras"])
    secreto = cast("str", entrada["secreto"])
    ahora = entrada["ahora"]
    assert type(ahora) is int
    tolerancia = entrada.get("toleranciaMs", 300000)
    assert type(tolerancia) is int

    if esperado["valido"] is True:
        assert set(esperado) == {"valido", "evento"}
        evento = webhooks.verificar(cuerpo, cabeceras, secreto=secreto, ahora=ahora, tolerancia_ms=tolerancia)
        assert evento == esperado["evento"]
        # Los mismos bytes como texto dan lo mismo.
        texto = webhooks.verificar(
            cuerpo.decode("utf-8"), cabeceras, secreto=secreto, ahora=ahora, tolerancia_ms=tolerancia
        )
        assert texto == esperado["evento"]

        por_nombre = {k.lower(): v for k, v in cabeceras.items()}
        firmadas = webhooks.firmar(cuerpo, secreto, por_nombre["x-enrolamiento-fecha"])
        assert {k.lower(): v for k, v in firmadas.items()} == por_nombre
        return

    assert esperado == {"valido": False, "error": "ErrorDeFirma"}
    with pytest.raises(ErrorDeFirma) as capturado:
        webhooks.verificar(cuerpo, cabeceras, secreto=secreto, ahora=ahora, tolerancia_ms=tolerancia)
    mensaje = str(capturado.value)
    assert secreto not in mensaje
    assert secreto not in repr(capturado.value)
    assert cuerpo.decode("utf-8", "replace") not in mensaje
    for nombre, valor in cabeceras.items():
        if nombre.lower() == "x-enrolamiento-firma":
            hexadecimal = valor.removeprefix("sha256=")
            assert hexadecimal == "" or hexadecimal not in mensaje
    assert capturado.value.__cause__ is None
    assert capturado.value.__context__ is None
