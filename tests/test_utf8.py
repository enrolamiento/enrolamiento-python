"""U1 (decodificación), el BOM de U2 y el recorrido de U3 (`_nucleo/utf8.py`)."""

from __future__ import annotations

import sys

import pytest
from hypothesis import given
from hypothesis import strategies as st

from enrolamiento._nucleo.utf8 import (
    decodificar,
    sin_bom,
    sin_surrogates,
    texto_sin_surrogates,
    tiene_surrogates,
)

F = "\ufffd"


@pytest.mark.parametrize(
    ("hexa", "esperado"),
    [
        ("61F18080E180C2628063 80BF64", f"a{F}{F}{F}b{F}c{F}{F}d"),  # tabla 3-8 de Unicode
        ("E282", F),  # un € cortado
        ("C0AF", F + F),  # una / sobrelarga
        ("EDA080", F * 3),  # un surrogate codificado
        ("E9", F),  # con charset=iso-8859-1: igual, no é
        ("F09F98", F),  # un emoji cortado: uno, no tres
        ("F4908080", F * 4),  # fuera de U+10FFFF
        ("EFBB", F),  # un BOM cortado
        ("EFBBBF7B7D", "\ufeff{}"),  # U1 no quita el BOM
    ],
)
def test_u1_un_reemplazo_por_subparte_maximal(hexa: str, esperado: str) -> None:
    assert decodificar(bytes.fromhex(hexa.replace(" ", ""))) == esperado


def test_lo_valido_se_copia_igual() -> None:
    texto = "Peñalolén € 😀 \ufffd \ufeff"
    assert decodificar(texto.encode("utf-8")) == texto


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [("\ufeff{}", "{}"), ("\ufeff\ufeff{}", "\ufeff{}"), ("{}", "{}"), ("", ""), (" \ufeff", " \ufeff")],
)
def test_sin_bom_quita_uno_solo_y_solo_al_comienzo(texto: str, esperado: str) -> None:
    assert sin_bom(texto) == esperado


def test_texto_sin_surrogates() -> None:
    assert texto_sin_surrogates("a\ud800b\udfffc") == f"a{F}b{F}c"
    sin_cambios = "abc😀"
    assert texto_sin_surrogates(sin_cambios) is sin_cambios


def test_sin_surrogates_recorre_claves_y_valores() -> None:
    valor: object = {"a\ud800": ["x\udc00", {"b": "\udbff", "c": [[["\udfff"]]]}], "n": 1, "z": None, "t": True}
    assert sin_surrogates(valor) == {f"a{F}": [f"x{F}", {"b": F, "c": [[[F]]]}], "n": 1, "z": None, "t": True}


def test_claves_que_quedan_iguales_gana_la_ultima_en_el_lugar_de_la_primera() -> None:
    reparado = sin_surrogates(dict(zip(["x", "\ud800", "y", "\udfff"], [0, 1, 3, 2], strict=True)))
    assert reparado == {"x": 0, F: 2, "y": 3}
    assert isinstance(reparado, dict)
    assert list(reparado) == ["x", F, "y"]  # pyright: ignore[reportUnknownArgumentType]


def test_un_escalar_o_un_texto_sueltos() -> None:
    assert sin_surrogates("\ud800") == F
    assert sin_surrogates(42) == 42
    assert sin_surrogates(None) is None


def test_un_documento_profundo_no_agota_la_pila() -> None:
    profundo: object = "\ud800"
    for _ in range(sys.getrecursionlimit() * 3):
        profundo = [profundo]
    assert tiene_surrogates(profundo)
    reparado = sin_surrogates(profundo)
    assert not tiene_surrogates(reparado)


def test_tiene_surrogates() -> None:
    assert not tiene_surrogates({"a": ["b", 1, None, {"c": "d"}]})
    assert tiene_surrogates({"a\udc00": 1})
    assert tiene_surrogates([1, {"a": "\ud800"}])


@given(st.binary(max_size=64))
def test_decodificar_nunca_lanza_ni_deja_surrogates(cuerpo: bytes) -> None:
    texto = decodificar(cuerpo)
    assert not tiene_surrogates(texto)
    texto.encode("utf-8")  # siempre codificable


_TEXTOS_CON_SURROGATES = st.text(alphabet=st.characters() | st.integers(0xD800, 0xDFFF).map(chr), max_size=8)
_JSON_CON_SURROGATES = st.recursive(
    st.none() | st.booleans() | st.integers() | _TEXTOS_CON_SURROGATES,
    lambda hijos: st.lists(hijos, max_size=4) | st.dictionaries(_TEXTOS_CON_SURROGATES, hijos, max_size=4),
    max_leaves=20,
)


@given(_JSON_CON_SURROGATES)
def test_sin_surrogates_siempre_deja_texto_codificable(valor: object) -> None:
    assert not tiene_surrogates(sin_surrogates(valor))
