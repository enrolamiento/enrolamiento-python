"""`vectors/webhooks.json` de sdk-conformance (guía 7), por la API pública.

Los vectores se leen de la carpeta que diga `ENROLAMIENTO_VECTORES`. Si la variable falta, la carpeta no tiene
`webhooks.json` o el archivo trae una forma que este ejecutor no conoce, la prueba **falla**: no se saltea.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
from pathlib import Path
from typing import cast

import pytest

from enrolamiento import ErrorDeFirma, webhooks

# TODO(integración): usar tests/conformance/vectores.py cuando exista; este lector mínimo es solo para webhooks.
_VERSION = 1
_CLAVES_DEL_CASO = {"nombre", "entrada", "esperado"}
_CLAVES_DE_ENTRADA = {"cuerpoBase64", "cabeceras", "secreto", "ahora", "toleranciaMs"}
_CLAVES_DE_ENTRADA_OBLIGATORIAS = {"cuerpoBase64", "cabeceras", "secreto", "ahora"}
_CLAVES_DE_ESPERADO = {"valido", "evento", "error"}


class VectorInvalido(Exception):
    pass


def _leer_casos() -> list[dict[str, object]]:
    carpeta = os.environ.get("ENROLAMIENTO_VECTORES")
    if not carpeta:
        raise VectorInvalido("Falta ENROLAMIENTO_VECTORES: la carpeta `vectors` de sdk-conformance.")
    archivo = Path(carpeta) / "webhooks.json"
    if not archivo.is_file():
        raise VectorInvalido(f"No está {archivo}.")
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    if not isinstance(datos, dict) or set(cast("dict[str, object]", datos)) != {"version", "casos"}:
        raise VectorInvalido("webhooks.json no tiene la forma { version, casos }.")
    datos = cast("dict[str, object]", datos)
    if type(datos["version"]) is not int or datos["version"] != _VERSION:
        raise VectorInvalido(f"webhooks.json trae la versión {datos['version']!r}; este ejecutor conoce la {_VERSION}.")
    casos = datos["casos"]
    if not isinstance(casos, list) or not casos:
        raise VectorInvalido("webhooks.json no trae casos.")
    for caso in cast("list[object]", casos):
        _validar_caso(caso)
    return cast("list[dict[str, object]]", casos)


def _validar_caso(caso: object) -> None:
    if not isinstance(caso, dict):
        raise VectorInvalido("Un caso no es un objeto.")
    caso = cast("dict[str, object]", caso)
    nombre = caso.get("nombre")
    if set(caso) != _CLAVES_DEL_CASO or not isinstance(nombre, str):
        raise VectorInvalido(f"Caso con claves desconocidas o faltantes: {sorted(caso)}.")
    entrada, esperado = caso["entrada"], caso["esperado"]
    if not isinstance(entrada, dict) or not isinstance(esperado, dict):
        raise VectorInvalido(f"{nombre}: `entrada` y `esperado` deben ser objetos.")
    claves_entrada = set(cast("dict[str, object]", entrada))
    if not claves_entrada <= _CLAVES_DE_ENTRADA or not claves_entrada >= _CLAVES_DE_ENTRADA_OBLIGATORIAS:
        raise VectorInvalido(f"{nombre}: claves de `entrada` desconocidas o faltantes: {sorted(claves_entrada)}.")
    claves_esperado = set(cast("dict[str, object]", esperado))
    if not claves_esperado <= _CLAVES_DE_ESPERADO or "valido" not in claves_esperado:
        raise VectorInvalido(f"{nombre}: claves de `esperado` desconocidas: {sorted(claves_esperado)}.")


def _parametros() -> list[object]:
    try:
        casos = _leer_casos()
    except (VectorInvalido, OSError, ValueError) as error:
        return [pytest.param(str(error), id="vectores-ilegibles")]
    return [pytest.param(caso, id=cast("str", caso["nombre"])) for caso in casos]


@pytest.mark.parametrize("caso", _parametros())
def test_el_vector(caso: dict[str, object] | str) -> None:
    if isinstance(caso, str):
        pytest.fail(caso)
    entrada = cast("dict[str, object]", caso["entrada"])
    esperado = cast("dict[str, object]", caso["esperado"])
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
