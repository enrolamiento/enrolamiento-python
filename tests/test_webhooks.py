"""`enrolamiento.webhooks` (guía 7 y la regla de `vectors-v4`)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import random
import re
import traceback
from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import cast

import pytest

from enrolamiento import EnrolamientoError, ErrorDeConfiguracion, ErrorDeFirma, webhooks
from enrolamiento.webhooks import CabecerasDeWebhook

VARIABLE = "ENROLAMIENTO_WEBHOOK_SECRETO"

# El caso «firma válida» de `vectors/webhooks.json`.
CUERPO = base64.b64decode(
    "eyJldmVudG8iOiJjZXJ0aWZpY2FjaW9uLmZpbmFsaXphZGEiLCJpZCI6ImVudHJlZ2EtZGUtcHJ1ZWJhLTEiLCJmZWNoYSI6IjIwMjYtMTEtMzBUMD"
    "k6MDA6MDAtMDM6MDAiLCJydXQiOiIxMTExMTExMS0xIiwicmVzb2x1Y2lvbiI6eyJudW1lcm8iOjgwLCJmZWNoYSI6IjIwMjYtMTEtMzAifSwicmVz"
    "cGFsZG8iOm51bGx9"
)
FECHA = "2026-11-30T09:00:00-03:00"
FIRMA = "sha256=34e90f19448dadaa7e40859a91267366d261f456cf17c5d3145c280eebbc5c2f"
SECRETO = "secreto-de-prueba"
AHORA = 1796040000000
EVENTO: dict[str, object] = {
    "evento": "certificacion.finalizada",
    "id": "entrega-de-prueba-1",
    "fecha": "2026-11-30T09:00:00-03:00",
    "rut": "11111111-1",
    "resolucion": {"numero": 80, "fecha": "2026-11-30"},
    "respaldo": None,
}
CABECERAS = {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma": FIRMA}

# Un secreto que no aparece en ningún otro lado, para buscarlo en mensajes y en `repr`.
SECRETO_UNICO = "zq-secreto-que-no-debe-aparecer-7731"


@pytest.fixture(autouse=True)
def _sin_secreto_en_el_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(VARIABLE, raising=False)


def firma(secreto: str, fecha: str, cuerpo: bytes) -> str:
    return "sha256=" + hmac.new(secreto.encode(), fecha.encode() + b"." + cuerpo, hashlib.sha256).hexdigest()


def firmadas(cuerpo: bytes, fecha: str = FECHA, secreto: str = SECRETO) -> dict[str, str]:
    return {"X-Enrolamiento-Fecha": fecha, "X-Enrolamiento-Firma": firma(secreto, fecha, cuerpo)}


def ms(fecha: str) -> int:
    return round(datetime.fromisoformat(fecha).timestamp() * 1000)


# --- Las cabeceras como las entregan los frameworks (imitaciones, sin instalar nada) ---------------------------------


class HeadersDeDjango(Mapping[str, str]):
    """`request.headers` de Django (`HttpHeaders`): un Mapping que no distingue mayúsculas, con nombres en Title-Case."""

    def __init__(self, meta: Mapping[str, str]) -> None:
        self._datos = {
            clave[5:].replace("_", "-").title(): valor for clave, valor in meta.items() if clave.startswith("HTTP_")
        }

    def __getitem__(self, clave: str) -> str:
        for nombre, valor in self._datos.items():
            if nombre.lower() == clave.lower():
                return valor
        raise KeyError(clave)

    def __iter__(self) -> Iterator[str]:
        return iter(self._datos)

    def __len__(self) -> int:
        return len(self._datos)


class EnvironHeadersDeWerkzeug:
    """`request.headers` de Flask (`EnvironHeaders`): no es un Mapping y su iteración da pares, no claves."""

    def __init__(self, environ: Mapping[str, str]) -> None:
        self._environ = environ

    def _pares(self) -> list[tuple[str, str]]:
        return [
            (clave[5:].replace("_", "-").title(), valor)
            for clave, valor in self._environ.items()
            if clave.startswith("HTTP_")
        ]

    def __iter__(self) -> Iterator[tuple[str, str]]:
        return iter(self._pares())

    def get(self, clave: str, /) -> str | None:
        return self._environ.get("HTTP_" + clave.upper().replace("-", "_"))

    def items(self) -> Iterable[tuple[str, str]]:
        return self._pares()


class HeadersDeStarlette(Mapping[str, str]):
    """`request.headers` de FastAPI (Starlette): nombres en minúsculas, repetidas posibles; `get` da la primera."""

    def __init__(self, crudas: list[tuple[bytes, bytes]]) -> None:
        self._crudas = [(n.decode("latin-1").lower(), v.decode("latin-1")) for n, v in crudas]

    def __getitem__(self, clave: str) -> str:
        for nombre, valor in self._crudas:
            if nombre == clave.lower():
                return valor
        raise KeyError(clave)

    def __iter__(self) -> Iterator[str]:
        return iter(dict(self._crudas))

    def __len__(self) -> int:
        return len(self._crudas)


META_DE_DJANGO = {
    "REQUEST_METHOD": "POST",
    "CONTENT_TYPE": "application/json",
    "HTTP_HOST": "erp.example",
    "HTTP_X_ENROLAMIENTO_FECHA": FECHA,
    "HTTP_X_ENROLAMIENTO_FIRMA": FIRMA,
}

FORMAS_DE_CABECERAS: dict[str, CabecerasDeWebhook] = {
    "dict": dict(CABECERAS),
    "dict en minúsculas": {"x-enrolamiento-fecha": FECHA, "x-enrolamiento-firma": FIRMA},
    "dict en mayúsculas": {"X-ENROLAMIENTO-FECHA": FECHA, "X-ENROLAMIENTO-FIRMA": FIRMA},
    "Django request.headers": HeadersDeDjango(META_DE_DJANGO),
    "Django request.META": dict(META_DE_DJANGO),
    "Flask request.headers": EnvironHeadersDeWerkzeug(META_DE_DJANGO),
    "FastAPI request.headers": HeadersDeStarlette(
        [
            (b"host", b"erp.example"),
            (b"x-enrolamiento-fecha", FECHA.encode()),
            (b"x-enrolamiento-firma", FIRMA.encode()),
            (b"x-enrolamiento-firma", b"sha256=otra"),
        ]
    ),
    "valores con blanco alrededor": {"X-Enrolamiento-Fecha": " " + FECHA + " ", "X-Enrolamiento-Firma": "\t" + FIRMA},
    "listas (se usa el primer valor)": cast(
        "CabecerasDeWebhook",
        {"x-enrolamiento-fecha": [FECHA], "x-enrolamiento-firma": (FIRMA, "sha256=otra")},
    ),
}


@pytest.mark.parametrize("cabeceras", FORMAS_DE_CABECERAS.values(), ids=FORMAS_DE_CABECERAS.keys())
def test_cada_forma_de_cabeceras_da_el_mismo_evento(cabeceras: CabecerasDeWebhook) -> None:
    assert webhooks.verificar(CUERPO, cabeceras, secreto=SECRETO, ahora=AHORA) == EVENTO


@pytest.mark.parametrize(
    "cuerpo",
    [CUERPO, CUERPO.decode(), bytearray(CUERPO), memoryview(CUERPO)],
    ids=["bytes", "str", "bytearray", "memoryview"],
)
def test_el_cuerpo_crudo_como_bytes_o_texto(cuerpo: bytes) -> None:
    assert webhooks.verificar(cuerpo, CABECERAS, secreto=SECRETO, ahora=AHORA) == EVENTO


def test_las_claves_que_no_son_texto_se_ignoran() -> None:
    cabeceras = cast("CabecerasDeWebhook", {1: "x", None: "y", **CABECERAS})
    assert webhooks.verificar(CUERPO, cabeceras, secreto=SECRETO, ahora=AHORA) == EVENTO


@pytest.mark.parametrize(
    "cabeceras",
    [
        {"X-Enrolamiento-Fecha": FECHA},
        {"X-Enrolamiento-Firma": FIRMA},
        {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma": " \t"},
        {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma": []},
        {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma": 7},
        {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma": b"sha256=00"},
        {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma ": FIRMA},
        {},
    ],
)
def test_una_cabecera_que_falta_o_esta_vacia_lanza_error_de_firma(cabeceras: dict[str, object]) -> None:
    with pytest.raises(ErrorDeFirma, match="Falta la cabecera"):
        webhooks.verificar(CUERPO, cast("CabecerasDeWebhook", cabeceras), secreto=SECRETO, ahora=AHORA)


def test_un_blanco_unicode_no_se_recorta() -> None:
    cabeceras = {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma": FIRMA + " "}
    with pytest.raises(ErrorDeFirma, match="no corresponde"):
        webhooks.verificar(CUERPO, cabeceras, secreto=SECRETO, ahora=AHORA)


class _CabecerasQueFallan:
    def get(self, clave: str, /) -> str | None:
        raise RuntimeError("detalle ajeno con " + SECRETO_UNICO)

    def items(self) -> Iterable[tuple[str, str]]:
        return []


@pytest.mark.parametrize("cabeceras", [_CabecerasQueFallan(), None, ["X-Enrolamiento-Fecha", FECHA]])
def test_cabeceras_con_otra_forma_dan_error_de_configuracion_fijo(cabeceras: object) -> None:
    with pytest.raises(ErrorDeConfiguracion, match="no se pudieron leer las cabeceras") as capturado:
        webhooks.verificar(CUERPO, cast("CabecerasDeWebhook", cabeceras), secreto=SECRETO, ahora=AHORA)
    assert SECRETO_UNICO not in str(capturado.value)
    assert capturado.value.__cause__ is None
    assert capturado.value.__context__ is None


# --- El secreto -------------------------------------------------------------------------------------------------------


def test_sin_secreto_ni_variable_lanza_error_de_configuracion() -> None:
    with pytest.raises(ErrorDeConfiguracion, match=VARIABLE):
        webhooks.verificar(CUERPO, CABECERAS, ahora=AHORA)


def test_el_secreto_se_exige_antes_que_las_cabeceras() -> None:
    with pytest.raises(ErrorDeConfiguracion):
        webhooks.verificar(b"no es json", {})


def test_el_secreto_del_entorno_verifica(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, SECRETO)
    assert webhooks.verificar(CUERPO, CABECERAS, ahora=AHORA) == EVENTO


def test_el_secreto_del_entorno_se_lee_en_cada_llamada(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, SECRETO)
    assert webhooks.verificar(CUERPO, CABECERAS, ahora=AHORA) == EVENTO
    monkeypatch.setenv(VARIABLE, "otro-secreto")
    with pytest.raises(ErrorDeFirma):
        webhooks.verificar(CUERPO, CABECERAS, ahora=AHORA)
    monkeypatch.delenv(VARIABLE)
    with pytest.raises(ErrorDeConfiguracion):
        webhooks.verificar(CUERPO, CABECERAS, ahora=AHORA)


def test_el_secreto_de_las_opciones_gana_al_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "otro-secreto")
    assert webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO, ahora=AHORA) == EVENTO


def test_un_secreto_vacio_en_las_opciones_no_cae_al_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, SECRETO)
    with pytest.raises(ErrorDeConfiguracion, match="vacío"):
        webhooks.verificar(CUERPO, CABECERAS, secreto="", ahora=AHORA)


def test_un_secreto_vacio_en_el_entorno_lanza_error_de_configuracion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "")
    with pytest.raises(ErrorDeConfiguracion, match=VARIABLE):
        webhooks.verificar(CUERPO, CABECERAS, ahora=AHORA)


@pytest.mark.parametrize("secreto", [12345, b"secreto-de-prueba", ["secreto"]])
def test_un_secreto_que_no_es_texto_lanza_error_de_configuracion(secreto: object) -> None:
    with pytest.raises(ErrorDeConfiguracion, match="debe ser un texto"):
        webhooks.verificar(CUERPO, CABECERAS, secreto=cast("str", secreto), ahora=AHORA)


def test_un_secreto_con_un_surrogate_suelto_lanza_error_de_configuracion() -> None:
    with pytest.raises(ErrorDeConfiguracion, match="UTF-8") as capturado:
        webhooks.verificar(CUERPO, CABECERAS, secreto="secreto\ud800", ahora=AHORA)
    assert capturado.value.__context__ is None


def test_el_secreto_se_usa_como_texto_utf8_y_no_como_hexadecimal() -> None:
    secreto = "añ0f"
    cabeceras = firmadas(CUERPO, secreto=secreto)
    assert cabeceras["X-Enrolamiento-Firma"] == firma(secreto, FECHA, CUERPO)
    assert webhooks.verificar(CUERPO, cabeceras, secreto=secreto, ahora=AHORA) == EVENTO


# --- Opciones ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("tolerancia", "ahora"),
    [
        (-1, AHORA),
        (1.5, AHORA),
        (float("inf"), AHORA),
        ("300000", AHORA),
        (True, AHORA),
        (None, AHORA),
        (300000, "1796040000000"),
        (300000, float(AHORA)),
        (300000, float("nan")),
        (300000, True),
    ],
)
def test_una_opcion_invalida_lanza_error_de_configuracion(tolerancia: object, ahora: object) -> None:
    with pytest.raises(ErrorDeConfiguracion):
        webhooks.verificar(
            CUERPO, CABECERAS, secreto=SECRETO, tolerancia_ms=cast("int", tolerancia), ahora=cast("int", ahora)
        )


def test_las_opciones_van_solo_por_nombre() -> None:
    verificar = cast("Callable[..., object]", webhooks.verificar)
    with pytest.raises(TypeError):
        verificar(CUERPO, CABECERAS, SECRETO)


def test_tolerancia_cero_acepta_solo_la_fecha_exacta() -> None:
    exacto = ms(FECHA)
    assert webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO, ahora=exacto, tolerancia_ms=0) == EVENTO
    for ahora in (exacto + 1, exacto - 1):
        with pytest.raises(ErrorDeFirma, match="tolerancia"):
            webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO, ahora=ahora, tolerancia_ms=0)


def test_la_tolerancia_por_omision_es_de_cinco_minutos_hacia_atras_y_adelante() -> None:
    exacto = ms(FECHA)
    for ahora in (exacto + 300000, exacto - 300000):
        assert webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO, ahora=ahora) == EVENTO
    for ahora in (exacto + 300001, exacto - 300001):
        with pytest.raises(ErrorDeFirma):
            webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO, ahora=ahora)


def test_sin_ahora_usa_el_reloj() -> None:
    with pytest.raises(ErrorDeFirma, match="tolerancia"):
        webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO)
    reciente = webhooks.firmar(CUERPO, SECRETO)
    assert webhooks.verificar(CUERPO, reciente, secreto=SECRETO) == EVENTO


# --- El orden de la guía 7 --------------------------------------------------------------------------------------------


def test_la_firma_se_revisa_antes_que_la_fecha() -> None:
    cabeceras = {"X-Enrolamiento-Fecha": "ayer", "X-Enrolamiento-Firma": "sha256=" + "0" * 64}
    with pytest.raises(ErrorDeFirma, match="X-Enrolamiento-Firma no corresponde"):
        webhooks.verificar(CUERPO, cabeceras, secreto=SECRETO, ahora=AHORA)


def test_la_fecha_se_revisa_antes_que_el_cuerpo() -> None:
    cuerpo = b"no es json"
    with pytest.raises(ErrorDeFirma, match="tolerancia"):
        webhooks.verificar(cuerpo, firmadas(cuerpo, "2020-01-01T00:00:00Z"), secreto=SECRETO, ahora=AHORA)


@pytest.mark.parametrize(
    "recibida",
    [
        FIRMA.upper().replace("SHA256=", "sha256="),
        FIRMA.replace("sha256=", "SHA256="),
        FIRMA.removeprefix("sha256="),
        FIRMA + "00",
        FIRMA[:-2],
        "sha256=",
        "sha256=" + "ñ" * 64,
        "sha256=\ud800" + "0" * 63,
    ],
)
def test_una_firma_que_no_es_exactamente_la_esperada_se_rechaza(recibida: str) -> None:
    cabeceras = {"X-Enrolamiento-Fecha": FECHA, "X-Enrolamiento-Firma": recibida}
    with pytest.raises(ErrorDeFirma, match="no corresponde"):
        webhooks.verificar(CUERPO, cabeceras, secreto=SECRETO, ahora=AHORA)


def test_la_comparacion_usa_compare_digest(monkeypatch: pytest.MonkeyPatch) -> None:
    llamadas: list[tuple[bytes, bytes]] = []
    original = hmac.compare_digest

    def espia(a: bytes, b: bytes) -> bool:
        llamadas.append((a, b))
        return original(a, b)

    monkeypatch.setattr(hmac, "compare_digest", espia)
    assert webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO, ahora=AHORA) == EVENTO
    assert len(llamadas) == 1


# --- El cuerpo crudo --------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("cuerpo", [dict(EVENTO), [1, 2, 3]], ids=["dict", "list"])
def test_un_cuerpo_ya_parseado_lanza_error_de_configuracion_util(cuerpo: object) -> None:
    with pytest.raises(ErrorDeConfiguracion, match="ya viene parseado") as capturado:
        webhooks.verificar(cast("bytes", cuerpo), CABECERAS, secreto=SECRETO, ahora=AHORA)
    mensaje = str(capturado.value)
    assert "request.body" in mensaje
    assert "request.get_data()" in mensaje
    assert "await request.body()" in mensaje


@pytest.mark.parametrize("cuerpo", [None, 42, object()])
def test_un_cuerpo_que_no_es_bytes_ni_texto_lanza_error_de_configuracion(cuerpo: object) -> None:
    with pytest.raises(ErrorDeConfiguracion, match="bytes o texto"):
        webhooks.verificar(cast("bytes", cuerpo), CABECERAS, secreto=SECRETO, ahora=AHORA)


def test_un_texto_que_no_se_codifica_en_utf8_no_es_el_cuerpo_firmado() -> None:
    with pytest.raises(ErrorDeFirma, match="bytes crudos"):
        webhooks.verificar('{"evento":"x\ud800"}', CABECERAS, secreto=SECRETO, ahora=AHORA)


def test_un_evento_desconocido_se_devuelve_igual() -> None:
    cuerpo = b'{"evento":"cosa.nueva","id":"entrega-x","detalle":{"a":[1,2]}}'
    evento = webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)
    assert evento == {"evento": "cosa.nueva", "id": "entrega-x", "detalle": {"a": [1, 2]}}


@pytest.mark.parametrize(
    "cuerpo",
    [
        b"",
        b"hola",
        b"[1,2,3]",
        b'"evento"',
        b"null",
        b'{"id":"x"}',
        b'{"evento":7}',
        b'{"evento":null}',
        b"{}",
        b'{"evento":"x"} {}',
        b"\xc2\xa0{}",
    ],
)
def test_un_cuerpo_firmado_que_no_es_un_evento_lanza_error_de_firma(cuerpo: bytes) -> None:
    with pytest.raises(ErrorDeFirma, match="El cuerpo verificado") as capturado:
        webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)
    assert capturado.value.__context__ is None


# --- La regla de `vectors-v4`: firma sobre los bytes crudos, JSON con U1 a U5 -----------------------------------------

BOM = b"\xef\xbb\xbf"
EVENTO_CORTO = b'{"evento":"prueba","n":1}'


def test_un_bom_es_parte_de_lo_firmado_y_despues_se_quita() -> None:
    cuerpo = BOM + EVENTO_CORTO
    assert webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA) == {"evento": "prueba", "n": 1}


def test_un_bom_en_un_cuerpo_de_texto_tambien_es_parte_de_lo_firmado() -> None:
    cuerpo = BOM + EVENTO_CORTO
    texto = "﻿" + EVENTO_CORTO.decode()
    assert webhooks.verificar(texto, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA) == {"evento": "prueba", "n": 1}


def test_un_bom_agregado_despues_de_firmar_rompe_la_firma() -> None:
    with pytest.raises(ErrorDeFirma, match="no corresponde"):
        webhooks.verificar(BOM + EVENTO_CORTO, firmadas(EVENTO_CORTO), secreto=SECRETO, ahora=AHORA)


def test_un_bom_quitado_despues_de_firmar_rompe_la_firma() -> None:
    with pytest.raises(ErrorDeFirma, match="no corresponde"):
        webhooks.verificar(EVENTO_CORTO, firmadas(BOM + EVENTO_CORTO), secreto=SECRETO, ahora=AHORA)


@pytest.mark.parametrize(
    "cuerpo",
    [BOM + BOM + EVENTO_CORTO, b"\xef\xbb" + EVENTO_CORTO, b" " + BOM + EVENTO_CORTO, BOM],
    ids=["dos BOM", "BOM cortado", "BOM después de un espacio", "solo un BOM"],
)
def test_solo_se_quita_un_bom_inicial(cuerpo: bytes) -> None:
    with pytest.raises(ErrorDeFirma, match="El cuerpo verificado"):
        webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)


@pytest.mark.parametrize(
    "cuerpo",
    [
        rb'{"evento":"prueba","nota":"\ud800"}',
        rb'{"evento":"prueba","nota":"a\udc00b"}',
        rb'{"evento":"prueba","nota":"\ud83d x"}',
        rb'{"evento":"prueba","nota":"\ude00\ud83d"}',
        rb'{"evento":"prueba","\ud800":1}',
        rb'{"evento":"prueba","lista":[{"x":["\udfff"]}]}',
        rb'{"evento":"\ud800"}',
    ],
)
def test_un_surrogate_escapado_sin_pareja_invalida_el_cuerpo(cuerpo: bytes) -> None:
    with pytest.raises(ErrorDeFirma, match="no es JSON en UTF-8 válido"):
        webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)


def test_un_par_de_surrogates_escapado_es_su_caracter() -> None:
    cuerpo = rb'{"evento":"prueba","nota":"\ud83d\ude00","\uD83D\uDE00":true}'
    evento = webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)
    assert evento == {"evento": "prueba", "nota": "\U0001f600", "\U0001f600": True}


def test_una_barra_escapada_antes_de_u_es_texto_literal() -> None:
    cuerpo = rb'{"evento":"prueba","nota":"\\ud800"}'
    evento = webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)
    assert evento == {"evento": "prueba", "nota": "\\ud800"}


@pytest.mark.parametrize(
    "cuerpo",
    [
        b'{"evento":"prueba","nota":"Pe\xf1alol\xe9n"}',
        b'{"evento":"prueba","nota":"\xed\xa0\x80"}',
        b'{"evento":"prueba","nota":"\xe2\x82"}',
        b'{"evento":"prueba","nota":"\xc0\xaf"}',
        b'\xff{"evento":"prueba"}',
    ],
)
def test_bytes_que_no_son_utf8_invalidan_el_cuerpo(cuerpo: bytes) -> None:
    with pytest.raises(ErrorDeFirma, match="no es JSON en UTF-8 válido"):
        webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)


def test_utf16_no_se_detecta_por_su_cuenta() -> None:
    cuerpo = '{"evento":"prueba"}'.encode("utf-16")
    with pytest.raises(ErrorDeFirma, match="no es JSON en UTF-8 válido"):
        webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)


@pytest.mark.parametrize("constante", [b"NaN", b"Infinity", b"-Infinity", b"[NaN]"])
def test_nan_e_infinity_no_son_json(constante: bytes) -> None:
    cuerpo = b'{"evento":"prueba","x":' + constante + b"}"
    with pytest.raises(ErrorDeFirma, match="no es JSON en UTF-8 válido"):
        webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)


def test_con_una_clave_repetida_gana_la_ultima_entera() -> None:
    cuerpo = b'{"evento":"prueba","a":{"b":1},"a":{"c":2}}'
    evento = webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)
    assert evento == {"evento": "prueba", "a": {"c": 2}}


def test_el_blanco_de_json_alrededor_se_acepta() -> None:
    cuerpo = BOM + b' \t\r\n{"evento":"prueba"}\n'
    assert webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA) == {"evento": "prueba"}


def test_un_cuerpo_muy_anidado_no_escapa_como_recursion_error() -> None:
    cuerpo = b'{"evento":"prueba","x":' + b"[" * 200000 + b"]" * 200000 + b"}"
    with pytest.raises(ErrorDeFirma) as capturado:
        webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)
    assert capturado.value.__context__ is None


def test_un_cuerpo_anidado_a_64_niveles_se_lee() -> None:
    cuerpo = b'{"evento":"prueba","x":' + b"[" * 64 + b"]" * 64 + b"}"
    evento = webhooks.verificar(cuerpo, firmadas(cuerpo), secreto=SECRETO, ahora=AHORA)
    assert evento["evento"] == "prueba"


# --- La fecha ---------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "fecha",
    [
        "ayer",
        "2026-02-31T00:00:00Z",
        "2026-02-30T00:00:00Z",
        "2026-02-29T00:00:00Z",
        "2100-02-29T00:00:00Z",
        "2026-04-31T00:00:00Z",
        "2026-13-01T00:00:00Z",
        "2026-00-10T00:00:00Z",
        "2026-11-00T00:00:00Z",
        "2026-11-30T24:00:00Z",
        "2026-11-30T25:00:00Z",
        "2026-11-30T09:60:00Z",
        "2026-11-30T09:00:60Z",
        "2026-11-30T09:00:00+24:00",
        "2026-11-30T09:00:00+23:60",
        "2026-11-30T09:00:00",
        "2026-11-30 09:00:00Z",
        "2026-11-30t09:00:00Z",
        "2026-11-30T09:00:00z",
        "20261130T090000Z",
        "2026-11-30T09:00:00+0300",
        "2026-11-30T09:00:00+03",
        "2026-11-30T09:00:00,5Z",
        "2026-11-30T09:00:00.Z",
        "2026-11-30T09:00Z",
        "2026-W48-1T09:00:00Z",
        "+2026-11-30T09:00:00Z",
        "٢٠٢٦-11-30T09:00:00Z",
        "２０２６-11-30T09:00:00Z",
        "2026-11-30T09:00:00Z\nX",
    ],
)
def test_una_fecha_ilegible_o_imposible_es_una_firma_mal_formada(fecha: str) -> None:
    cuerpo = EVENTO_CORTO
    cabeceras = {"X-Enrolamiento-Fecha": fecha, "X-Enrolamiento-Firma": firma(SECRETO, fecha.strip(" \n"), cuerpo)}
    with pytest.raises(ErrorDeFirma, match="no es una fecha legible") as capturado:
        webhooks.verificar(cuerpo, cabeceras, secreto=SECRETO, ahora=AHORA, tolerancia_ms=10**15)
    assert capturado.value.__context__ is None


@pytest.mark.parametrize(
    ("fecha", "esperado"),
    [
        ("2026-11-30T09:00:00-03:00", "2026-11-30T12:00:00+00:00"),
        ("2026-11-30T12:00:00Z", "2026-11-30T12:00:00+00:00"),
        ("2026-11-30T12:00:00.5Z", "2026-11-30T12:00:00.500+00:00"),
        ("2026-11-30T12:00:00.123999Z", "2026-11-30T12:00:00.123+00:00"),
        ("2026-11-30T12:00:00.000000000001Z", "2026-11-30T12:00:00+00:00"),
        ("2028-02-29T00:00:00Z", "2028-02-29T00:00:00+00:00"),
        ("2000-02-29T00:00:00Z", "2000-02-29T00:00:00+00:00"),
        ("2026-12-31T23:59:59+23:59", "2026-12-31T00:00:59+00:00"),
        ("2026-01-01T00:00:00-23:59", "2026-01-01T23:59:00+00:00"),
        ("2026-11-30T12:00:00-00:00", "2026-11-30T12:00:00+00:00"),
    ],
)
def test_una_fecha_valida_se_lee_al_milisegundo(fecha: str, esperado: str) -> None:
    exacto = ms(esperado)
    cuerpo = EVENTO_CORTO
    assert webhooks.verificar(cuerpo, firmadas(cuerpo, fecha), secreto=SECRETO, ahora=exacto, tolerancia_ms=0) == {
        "evento": "prueba",
        "n": 1,
    }


def test_el_instante_coincide_con_datetime_en_fechas_al_azar() -> None:
    azar = random.Random(20261209)
    inicio = datetime(1, 1, 1, tzinfo=timezone.utc)
    for _ in range(5000):
        momento = inicio + timedelta(
            days=azar.randrange(1, 3652057), seconds=azar.randrange(86400), milliseconds=azar.randrange(1000)
        )
        desfase = azar.randrange(-(24 * 60 - 1), 24 * 60)
        local = momento.astimezone(timezone(timedelta(minutes=desfase)))
        texto = local.isoformat(timespec="milliseconds")
        esperado = (momento - datetime(1970, 1, 1, tzinfo=timezone.utc)) // timedelta(milliseconds=1)
        assert webhooks._instante(texto) == esperado, texto  # pyright: ignore[reportPrivateUsage]


# --- firmar -----------------------------------------------------------------------------------------------------------


def test_firmar_devuelve_las_dos_cabeceras_que_verificar_exige() -> None:
    assert webhooks.firmar(CUERPO, SECRETO, FECHA) == CABECERAS
    assert webhooks.firmar(CUERPO.decode(), SECRETO, FECHA) == CABECERAS


def test_firmar_sin_fecha_usa_la_hora_actual_en_iso_utc_con_milisegundos() -> None:
    antes = datetime.now(timezone.utc) - timedelta(milliseconds=1)
    cabeceras = webhooks.firmar(CUERPO, SECRETO)
    despues = datetime.now(timezone.utc)
    fecha = cabeceras["X-Enrolamiento-Fecha"]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z", fecha, re.ASCII)
    assert antes <= datetime.fromisoformat(fecha.replace("Z", "+00:00")) <= despues
    assert webhooks.verificar(CUERPO, cabeceras, secreto=SECRETO) == EVENTO


@pytest.mark.parametrize("secreto", ["", None, 7, b"x"])
def test_firmar_sin_secreto_valido_lanza_error_de_configuracion(secreto: object) -> None:
    with pytest.raises(ErrorDeConfiguracion):
        webhooks.firmar(CUERPO, cast("str", secreto))


def test_firmar_no_lee_el_secreto_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, SECRETO)
    with pytest.raises(ErrorDeConfiguracion):
        webhooks.firmar(CUERPO, "")


@pytest.mark.parametrize(
    ("cuerpo", "fecha"),
    [(dict(EVENTO), FECHA), (None, FECHA), (CUERPO, 1796040000000), ('{"evento":"\ud800"}', FECHA)],
)
def test_firmar_con_argumentos_de_otra_forma_lanza_error_de_configuracion(cuerpo: object, fecha: object) -> None:
    with pytest.raises(ErrorDeConfiguracion):
        webhooks.firmar(cast("bytes", cuerpo), SECRETO, cast("str", fecha))


# --- Secretos y errores limpios ---------------------------------------------------------------------------------------


def _errores_con_el_secreto() -> list[EnrolamientoError]:
    """Un error de cada rama de `verificar` y `firmar`, todas con `SECRETO_UNICO`."""
    errores: list[EnrolamientoError] = []
    cuerpo_no_json = b"no es json"
    llamadas: list[Callable[[], object]] = [
        lambda: webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO_UNICO, ahora=AHORA),
        lambda: webhooks.verificar(CUERPO, {}, secreto=SECRETO_UNICO, ahora=AHORA),
        lambda: webhooks.verificar(CUERPO, _CabecerasQueFallan(), secreto=SECRETO_UNICO, ahora=AHORA),
        lambda: webhooks.verificar(
            cuerpo_no_json, firmadas(cuerpo_no_json, secreto=SECRETO_UNICO), secreto=SECRETO_UNICO, ahora=AHORA
        ),
        lambda: webhooks.verificar(
            cuerpo_no_json,
            firmadas(cuerpo_no_json, "2026-02-31T00:00:00Z", SECRETO_UNICO),
            secreto=SECRETO_UNICO,
            ahora=AHORA,
        ),
        lambda: webhooks.verificar(CUERPO, firmadas(CUERPO, secreto=SECRETO_UNICO), secreto=SECRETO_UNICO),
        lambda: webhooks.verificar(
            cast("bytes", {}), CABECERAS, secreto=SECRETO_UNICO, ahora=AHORA
        ),
        lambda: webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO_UNICO + "\ud800", ahora=AHORA),
        lambda: webhooks.verificar(CUERPO, CABECERAS, secreto=SECRETO_UNICO, tolerancia_ms=-1),
        lambda: webhooks.verificar("\ud800", CABECERAS, secreto=SECRETO_UNICO, ahora=AHORA),
        lambda: webhooks.firmar(cast("bytes", None), SECRETO_UNICO),
        lambda: webhooks.firmar(CUERPO, SECRETO_UNICO, cast("str", 7)),
    ]
    for llamada in llamadas:
        with pytest.raises(EnrolamientoError) as capturado:
            llamada()
        errores.append(capturado.value)
    return errores


def test_el_secreto_nunca_aparece_en_un_mensaje_ni_en_un_repr_ni_en_la_traza() -> None:
    errores = _errores_con_el_secreto()
    assert len({type(e) for e in errores}) == 2
    for error in errores:
        assert SECRETO_UNICO not in str(error)
        assert SECRETO_UNICO not in repr(error)
        assert all(SECRETO_UNICO not in str(argumento) for argumento in error.args)
        assert SECRETO_UNICO not in "".join(traceback.format_exception(error))
        assert SECRETO_UNICO not in repr(vars(error))


def test_ningun_error_trae_cause_ni_context() -> None:
    for error in _errores_con_el_secreto():
        assert error.__cause__ is None, repr(error)
        assert error.__context__ is None, repr(error)


def test_ningun_mensaje_repite_la_firma_ni_la_fecha_recibidas() -> None:
    fecha = "2026-02-31T00:00:00Z"
    cabeceras = firmadas(EVENTO_CORTO, fecha)
    with pytest.raises(ErrorDeFirma) as capturado:
        webhooks.verificar(EVENTO_CORTO, cabeceras, secreto=SECRETO, ahora=AHORA)
    assert fecha not in str(capturado.value)
    assert cabeceras["X-Enrolamiento-Firma"][7:] not in str(capturado.value)


# --- Los ejemplos de Django, Flask y FastAPI (imitaciones de sus objetos) ---------------------------------------------


@dataclass
class _PedidoDeDjango:
    body: bytes
    META: dict[str, str]

    @property
    def headers(self) -> HeadersDeDjango:
        return HeadersDeDjango(self.META)


@dataclass
class _PedidoDeFlask:
    environ: dict[str, str]
    datos: bytes

    @property
    def headers(self) -> EnvironHeadersDeWerkzeug:
        return EnvironHeadersDeWerkzeug(self.environ)

    def get_data(self) -> bytes:
        return self.datos


@dataclass
class _PedidoDeFastApi:
    crudas: list[tuple[bytes, bytes]]
    datos: bytes

    @property
    def headers(self) -> HeadersDeStarlette:
        return HeadersDeStarlette(self.crudas)

    async def body(self) -> bytes:
        return self.datos


def _vista_django(request: _PedidoDeDjango) -> int:
    """Como en el README: una vista con `csrf_exempt` que lee `request.body`."""
    try:
        evento = webhooks.verificar(request.body, request.headers)
    except ErrorDeFirma:
        return 400
    return 200 if isinstance(evento["evento"], str) else 500


def _vista_flask(request: _PedidoDeFlask) -> int:
    try:
        webhooks.verificar(request.get_data(), request.headers)
    except ErrorDeFirma:
        return 400
    return 200


async def _vista_fastapi(request: _PedidoDeFastApi) -> int:
    try:
        webhooks.verificar(await request.body(), request.headers)
    except ErrorDeFirma:
        return 400
    return 200


def _meta(cabeceras: Mapping[str, str]) -> dict[str, str]:
    return {"REQUEST_METHOD": "POST"} | {
        "HTTP_" + nombre.upper().replace("-", "_"): valor for nombre, valor in cabeceras.items()
    }


def test_el_ejemplo_de_django(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, SECRETO)
    cabeceras = webhooks.firmar(CUERPO, SECRETO)
    assert _vista_django(_PedidoDeDjango(CUERPO, _meta(cabeceras))) == 200
    assert _vista_django(_PedidoDeDjango(CUERPO + b" ", _meta(cabeceras))) == 400


def test_el_ejemplo_de_flask(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, SECRETO)
    cabeceras = webhooks.firmar(CUERPO, SECRETO)
    assert _vista_flask(_PedidoDeFlask(_meta(cabeceras), CUERPO)) == 200
    assert _vista_flask(_PedidoDeFlask(_meta({}), CUERPO)) == 400


def test_el_ejemplo_de_fastapi(monkeypatch: pytest.MonkeyPatch) -> None:
    import asyncio

    monkeypatch.setenv(VARIABLE, SECRETO)
    cabeceras = webhooks.firmar(CUERPO, SECRETO)
    crudas = [(nombre.lower().encode(), valor.encode()) for nombre, valor in cabeceras.items()]
    assert asyncio.run(_vista_fastapi(_PedidoDeFastApi(crudas, CUERPO))) == 200
    assert asyncio.run(_vista_fastapi(_PedidoDeFastApi(crudas, b"{}"))) == 400
