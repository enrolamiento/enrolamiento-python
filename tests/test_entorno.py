"""`_nucleo/entorno.py`: el único lector de variables de entorno (guía 8)."""

from __future__ import annotations

import os

import pytest

from enrolamiento._nucleo import entorno

VARIABLE = "ENROLAMIENTO_PRUEBA_DEL_ENTORNO"


def test_devuelve_el_valor_definido(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "valor")
    assert entorno.leer(VARIABLE) == "valor"


def test_devuelve_none_si_no_esta_definida(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(VARIABLE, raising=False)
    assert entorno.leer(VARIABLE) is None


def test_un_valor_vacio_se_devuelve_vacio_y_no_como_ausente(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "")
    assert entorno.leer(VARIABLE) == ""


def test_se_lee_en_cada_llamada_sin_guardar_nada(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(VARIABLE, "uno")
    assert entorno.leer(VARIABLE) == "uno"
    monkeypatch.setenv(VARIABLE, "dos")
    assert entorno.leer(VARIABLE) == "dos"
    monkeypatch.delenv(VARIABLE)
    assert entorno.leer(VARIABLE) is None


def test_lee_os_environ(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(os.environ, VARIABLE, "escrito en os.environ")
    assert entorno.leer(VARIABLE) == "escrito en os.environ"


def test_el_modulo_no_guarda_valores() -> None:
    # Solo `leer`, `os` y lo que trae `from __future__`: ningún valor leído queda en el módulo.
    publicos = {nombre for nombre in vars(entorno) if not nombre.startswith("__")}
    assert publicos == {"annotations", "leer", "os"}
