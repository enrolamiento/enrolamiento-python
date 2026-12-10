"""La lectura del JSON (`_nucleo/json_.py`): «Un 2xx que no es JSON», U2, U3 y U5 de la guía 5."""

from __future__ import annotations

import json
import sys
import time
from collections.abc import Callable

import pytest
from hypothesis import given
from hypothesis import strategies as st

from enrolamiento._nucleo.json_ import leer_cuerpo_2xx, leer_json, leer_json_utf8_estricto
from enrolamiento._nucleo.utf8 import tiene_surrogates

F = "\ufffd"


# U3: los surrogates escapados


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        (r'"a\ud800b"', f"a{F}b"),
        (r'"a\udc00b"', f"a{F}b"),
        (r'"\udc00\ud800"', F + F),
        (r'"a\ud800"', f"a{F}"),
        (r'"\ud800A"', f"{F}A"),
        (r'"\ud800\u0041"', f"{F}A"),
        (r'"\ud800\\udc00"', F + r"\udc00"),
        (r'"\ud83d\ude00"', "😀"),
        (r'"\ud800\udc00\udbff\udfff"', "\U00010000\U0010ffff"),
        (r'"\uD800"', F),
        (r'"\uD83d\uDe00"', "😀"),
        (r'"\udbff|\udc00|\udfff|\ud7ff|\ue000"', f"{F}|{F}|{F}|\ud7ff|\ue000"),
        (r'"\ud800\ud800\udc00"', f"{F}\U00010000"),
        (r'"\ud800\udc00\udc00"', f"\U00010000{F}"),
        (r'"\\ud800"', r"\ud800"),
        (r'"\\\ud800"', "\\" + F),
        (r'"\"\ud800"', '"' + F),
        (r'"\n\t\/\b\f\r\ud800"', f"\n\t/\x08\f\r{F}"),
        ('"ñ\\ud800€\\udc00😀"', f"ñ{F}€{F}😀"),
        (r'{"a\ud800":1}', {f"a{F}": 1}),
        (r'{"\udc00":"\ud800"}', {F: F}),
        (
            r'[{"a":["x\ud800",{"b\udfff":"\udc00","c":[[["\ud800"]]]}]},"\udbff",1,null]',
            [{"a": [f"x{F}", {f"b{F}": F, "c": [[[F]]]}]}, F, 1, None],
        ),
        (r'{"x":0,"\ud800":1,"y":3,"\udfff":2}', {"x": 0, F: 2, "y": 3}),
        (r'{"\ufffd":1,"\ud800":2}', {F: 2}),
        (r'"\u00e9\u0041\ud7ff\ufffd"', f"éA\ud7ff{F}"),
        (' \n"\\ud800"\t ', F),
    ],
)
def test_u3_cada_surrogate_suelto_es_un_reemplazo(texto: str, esperado: object) -> None:
    es_json, valor = leer_json(texto)
    assert es_json
    assert valor == esperado
    assert not tiene_surrogates(valor)


def test_claves_que_quedan_iguales_conservan_el_orden_de_la_primera() -> None:
    _, valor = leer_json(r'{"x":0,"\ud800":1,"y":3,"\udfff":2}')
    assert isinstance(valor, dict)
    assert list(valor) == ["x", F, "y"]  # pyright: ignore[reportUnknownArgumentType]


def test_u5_una_clave_repetida_gana_la_ultima_entera() -> None:
    _, valor = leer_json('{"a":{"b":1},"z":0,"a":{"c":2}}')
    assert valor == {"a": {"c": 2}, "z": 0}
    assert isinstance(valor, dict)
    assert list(valor) == ["a", "z"]  # pyright: ignore[reportUnknownArgumentType]


@pytest.mark.parametrize(
    "texto",
    [
        r'"\ud8"',
        r'"\ud80',
        r'"\ud800\udc0"',
        r'"\ud800\u"',
        '"\\ud800\\',
        r'"\ud80g"',
        r'"\ud800\udcxz"',
        r"[\ud800]",
        r'"\ud800',
        '"\\\\',
        r'["\ud800",]',
        r'[,"\ud800"]',
        "NaN",
        "Infinity",
        "-Infinity",
        '{"a":[1,NaN]}',
        r'["\ud800",Infinity]',
        "",
        "١",  # un dígito que no es ASCII
        "{} {}",
        "\u00a0{}",
        "\ufeff{}",  # el BOM ya se quitó: otro no es blanco de JSON
        '"\x01"',  # un carácter de control sin escapar
        "01",
    ],
)
def test_lo_que_no_es_json_sigue_sin_serlo(texto: str) -> None:
    assert leer_json(texto) == (False, None)


def test_un_entero_mas_largo_de_lo_que_acepta_int_sigue_siendo_json() -> None:
    digitos = "9" * 5000
    es_json, valor = leer_json(digitos)
    assert es_json
    assert valor == float("inf") or isinstance(valor, int)


def test_64_niveles_se_leen_y_lo_que_agota_la_recursion_no_lanza() -> None:
    sesenta_y_cuatro = "[" * 64 + "1" + "]" * 64
    assert leer_json(sesenta_y_cuatro)[0]
    con_surrogate = '{"a":' * 63 + r'"\ud800"' + "}" * 63
    es_json, valor = leer_json(con_surrogate)
    assert es_json
    assert not tiene_surrogates(valor)
    # Más allá de 64 niveles queda fuera del contrato: según la versión, `json.loads` lo lee o agota la recursión
    # (`RecursionError`). Nunca lanza, y si no lo lee es «no es JSON».
    hondo = max(sys.getrecursionlimit() * 20, 200_000)
    es_json, valor = leer_json("[" * hondo + "]" * hondo)
    assert es_json or valor is None
    assert leer_json("[" * hondo) == (False, None)


# El cuerpo de un 2xx, en el orden de U2


@pytest.mark.parametrize(
    ("cuerpo", "esperado"),
    [
        (b'"texto"', "texto"),
        (b"true", True),
        (b"42", 42),
        (b" \t\r\n42\n", 42),
        (b'\xef\xbb\xbf{"a":1}', {"a": 1}),
        (b'{"Comentario":"X\xe2\x82Y"}', {"Comentario": f"X{F}Y"}),
        (b'"\xf0\x9f\x98"', F),
        (b'"\xc0\xaf"', F + F),
        (b'{"a\x80":1}', {f"a{F}": 1}),
        (b'\xef\xbb\xbf{"a":"\xff"}', {"a": F}),
        ('"a\ufeffb"'.encode(), "a\ufeffb"),
        ('\ufeff["\ufeff"]'.encode(), ["\ufeff"]),
        ('"\ufffd"'.encode(), F),
        (b'{"comuna":"Pe\xf1alol\xe9n"}', {"comuna": f"Pe{F}alol{F}n"}),
        (b'{"Total":3,"Detalle":{"Aprobadas":[1,2]}}', {"Total": 3, "Detalle": {"Aprobadas": [1, 2]}}),
    ],
)
def test_un_valor_json_completo_es_exito(cuerpo: bytes, esperado: object) -> None:
    lectura = leer_cuerpo_2xx(cuerpo)
    assert lectura.tipo == "valor"
    assert lectura.datos == esperado


def test_null_es_un_valor() -> None:
    lectura = leer_cuerpo_2xx(b"null")
    assert lectura.tipo == "valor"
    assert lectura.datos is None


@pytest.mark.parametrize("cuerpo", [b"", b" \t\r\n", b"\xef\xbb\xbf", b"\xef\xbb\xbf  \n"])
def test_sin_datos_es_none(cuerpo: bytes) -> None:
    lectura = leer_cuerpo_2xx(cuerpo)
    assert lectura.tipo == "sin_datos"
    assert lectura.datos is None


@pytest.mark.parametrize(
    "cuerpo",
    [
        "\u00a0{}".encode(),
        b"\x00{}",
        "\u2003{}".encode(),
        b"\xef\xbb\xbf\xef\xbb\xbf{}",
        "\u00a0".encode(),
        b'{"rut":"11111111-1","estado":',
        b"\x80{}",
        b"{}\xc2",
        b"\xef\xbb{}",
        b"\xef\xbb",
        b" \xef\xbb\xbf{}",
        b" \xef\xbb\xbf",
        b"\xef\xbb\xbf \x80",
        b"\xff",
        b"<html><body>OK</body></html>",
        b"listo, sin JSON",
        b"NaN",
        b'{"a":Infinity}',
    ],
)
def test_lo_que_no_es_json_es_no_json_con_el_cuerpo_completo(cuerpo: bytes) -> None:
    lectura = leer_cuerpo_2xx(cuerpo)
    assert lectura.tipo == "no_json"
    assert lectura.datos is None
    assert lectura.texto == cuerpo.decode("utf-8", "replace")


def test_el_texto_conserva_el_bom() -> None:
    assert leer_cuerpo_2xx(b"\xef\xbb\xbf<html>").texto == "\ufeff<html>"


# Propiedades


_PREFIJOS = [b"", b'"', b'{"a":"', b'["', b'\xef\xbb\xbf"', b"\xef\xbb\xbf", b" "]
_SUFIJOS = [b"", b'"', b'"}', b'"]']


@given(st.sampled_from(_PREFIJOS), st.binary(max_size=12), st.sampled_from(_SUFIJOS))
def test_un_2xx_de_bytes_al_azar_nunca_lanza_ni_deja_surrogates(prefijo: bytes, medio: bytes, sufijo: bytes) -> None:
    lectura = leer_cuerpo_2xx(prefijo + medio + sufijo)
    assert not tiene_surrogates(lectura.datos)
    assert not tiene_surrogates(lectura.texto)
    if lectura.tipo != "valor":
        assert lectura.datos is None


_ESCAPES = st.sampled_from(
    [r"\ud800", r"\udbff", r"\udc00", r"\udfff", r"\ud83d\ude00", r"\\", r"\"", "a", "ñ", r"\u0041"]
)


@given(st.lists(_ESCAPES, max_size=10), st.lists(_ESCAPES, max_size=4))
def test_u3_coincide_con_un_modelo(partes: list[str], clave: list[str]) -> None:
    """El modelo: `json.loads` sin U3, y después cada surrogate que queda es un U+FFFD."""
    texto = '{"' + "".join(clave) + '":["' + "".join(partes) + '"]}'
    es_json, valor = leer_json(texto)
    crudo: dict[str, list[str]] = json.loads(texto)
    modelo = {
        "".join(F if 0xD800 <= ord(c) <= 0xDFFF else c for c in k): [
            "".join(F if 0xD800 <= ord(c) <= 0xDFFF else c for c in v[0])
        ]
        for k, v in crudo.items()
    }
    assert es_json
    assert valor == modelo


# Rendimiento lineal


def _segundos(funcion: Callable[[], object]) -> float:
    mejor = float("inf")
    for _ in range(5):
        inicio = time.perf_counter()
        funcion()
        mejor = min(mejor, time.perf_counter() - inicio)
    return mejor


_HOSTILES: dict[str, Callable[[int], bytes]] = {
    "surrogates sueltos en una lista": lambda n: b"[" + b",".join([rb'"\ud800"'] * (n // 9)) + b"]",
    "claves con surrogates": lambda n: b"{" + b",".join(b'"\\udc00%d":1' % i for i in range(n // 14)) + b"}",
    "texto con escapes que no son surrogates": lambda n: b'"' + rb"\\ud800" * (n // 7) + b'"',
    "blanco de JSON": lambda n: b" " * n,
    "BOM y blanco no JSON": lambda n: b"\xef\xbb\xbf" + b"\xc2\xa0" * (n // 2),
}


@pytest.mark.parametrize("nombre", list(_HOSTILES))
def test_la_lectura_del_2xx_es_lineal(nombre: str) -> None:
    generar = _HOSTILES[nombre]
    grande = generar(1_600_000)
    cuarto = generar(400_000)

    t_grande = _segundos(lambda: leer_cuerpo_2xx(grande))
    t_cuarto = _segundos(lambda: leer_cuerpo_2xx(cuarto))

    assert t_grande <= max(t_cuarto * 10, 0.01), f"{nombre}: {t_cuarto:.4f}s → {t_grande:.4f}s"


def test_la_variante_estricta_rechaza_bytes_que_no_son_utf8() -> None:
    assert leer_json_utf8_estricto('{"a":"ñ"}'.encode()) == (True, {"a": "ñ"})
    assert leer_json_utf8_estricto(b'{"a":"\xf1"}') == (False, None)
    assert leer_json_utf8_estricto(b"\xed\xa0\x80") == (False, None)
    assert leer_json_utf8_estricto(b"NaN") == (False, None)
    assert leer_json_utf8_estricto(b'{"a":NaN}') == (False, None)
    assert leer_json_utf8_estricto(b'{"a":{"b":1},"a":{"c":2}}') == (True, {"a": {"c": 2}})


def test_la_variante_estricta_quita_un_solo_bom() -> None:
    assert leer_json_utf8_estricto(b"\xef\xbb\xbf{}") == (True, {})
    assert leer_json_utf8_estricto(b"\xef\xbb\xbf\xef\xbb\xbf{}") == (False, None)
    assert leer_json_utf8_estricto(b" \xef\xbb\xbf{}") == (False, None)
    assert leer_json_utf8_estricto(b"\xef\xbb{}") == (False, None)


@pytest.mark.parametrize(
    "cuerpo",
    [
        rb'"\ud800"',
        rb'"a\udc00b"',
        rb'"\udc00\ud800"',
        rb'"ab\ud800"',
        rb'"\ud800\\udc00"',
        rb'"\ud800\n"',
        rb'"\ud800x\udc00"',
        rb'"\uD800\uD800\uDC00"',
        rb'{"\ud800":1}',
        rb'{"a":"\ud800","a":"x"}',
        rb'{"a":["\udfff"],"a":1}',
    ],
)
def test_la_variante_estricta_rechaza_un_surrogate_escapado_sin_pareja(cuerpo: bytes) -> None:
    assert leer_json_utf8_estricto(cuerpo) == (False, None)


@pytest.mark.parametrize(
    ("cuerpo", "valor"),
    [
        (rb'"\ud83d\ude00 \uD83D\uDE00"', "\U0001f600 \U0001f600"),
        (rb'"\\ud800"', "\\ud800"),
        (rb'{"\\udc00":"\\\\"}', {"\\udc00": "\\\\"}),
        (rb'"\u0041\"\\"', 'A"\\'),
    ],
)
def test_la_variante_estricta_acepta_pares_y_barras_escapadas(cuerpo: bytes, valor: object) -> None:
    assert leer_json_utf8_estricto(cuerpo) == (True, valor)
