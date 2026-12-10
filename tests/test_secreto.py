from __future__ import annotations

import copy
import gc
import pickle
import weakref
from collections.abc import Callable

import pytest

from enrolamiento import ErrorDeConfiguracion
from enrolamiento._nucleo.secreto import Secreto, revelar

VALOR = "apikey-sembrada-7f3c"


def _sin_valor(texto: str) -> None:
    assert VALOR not in texto


def test_revelar_devuelve_el_valor() -> None:
    assert revelar(Secreto(VALOR)) == VALOR


def test_repr_str_y_format_no_muestran_el_valor() -> None:
    s = Secreto(VALOR)
    assert repr(s) == "[oculto]"
    assert str(s) == "[oculto]"
    assert f"{s}" == "[oculto]"
    assert f"{s!r}" == "[oculto]"
    _sin_valor(repr([s, {"k": s}]))


def test_vars_y_dir_no_exponen_el_valor() -> None:
    s = Secreto(VALOR)
    with pytest.raises(TypeError):
        vars(s)
    assert not hasattr(s, "__dict__")
    for nombre in dir(s):
        _sin_valor(nombre)
        _sin_valor(repr(getattr(s, nombre, None)))


def test_gc_get_referents_del_objeto_no_llega_al_valor() -> None:
    s = Secreto(VALOR)
    referidos = gc.get_referents(s)
    assert referidos == [Secreto]
    for r in referidos:
        assert r is not VALOR


def test_no_es_un_closure() -> None:
    s = Secreto(VALOR)
    for nombre in dir(s):
        miembro = getattr(s, nombre, None)
        funcion = getattr(miembro, "__func__", miembro)
        celdas = getattr(funcion, "__closure__", None)
        assert not celdas, nombre


_OPERACIONES: dict[str, Callable[[Secreto], object]] = {
    "pickle": pickle.dumps,
    "pickle-0": lambda s: pickle.dumps(s, protocol=0),
    "pickle-en-lista": lambda s: pickle.dumps([s], protocol=pickle.HIGHEST_PROTOCOL),
    "copy": copy.copy,
    "deepcopy": copy.deepcopy,
    "deepcopy-en-dict": lambda s: copy.deepcopy({"apikey": s}),
    "__reduce__": lambda s: s.__reduce__(),
    "__reduce_ex__": lambda s: s.__reduce_ex__(2),
    "__getstate__": lambda s: s.__getstate__(),
}


@pytest.mark.parametrize("operacion", list(_OPERACIONES.values()), ids=list(_OPERACIONES))
def test_no_se_copia_ni_se_serializa(operacion: Callable[[Secreto], object]) -> None:
    s = Secreto(VALOR)
    with pytest.raises(ErrorDeConfiguracion) as info:
        operacion(s)
    assert str(info.value) == "Un secreto no se puede copiar ni serializar."
    assert info.value.__cause__ is None
    assert info.value.__context__ is None
    _sin_valor(str(info.value))


def test_la_entrada_se_borra_cuando_el_secreto_se_libera() -> None:
    from enrolamiento._nucleo import secreto as modulo

    gc.collect()
    s = Secreto(VALOR)
    ref = weakref.ref(s)
    antes = len(modulo._valores)  # pyright: ignore[reportPrivateUsage]
    del s
    gc.collect()
    assert ref() is None
    assert len(modulo._valores) == antes - 1  # pyright: ignore[reportPrivateUsage]


def test_un_secreto_hecho_sin_init_no_tiene_valor() -> None:
    s = object.__new__(Secreto)
    with pytest.raises(ErrorDeConfiguracion) as info:
        revelar(s)
    assert info.value.__context__ is None


def test_dos_secretos_con_el_mismo_valor_son_distintos() -> None:
    a, b = Secreto(VALOR), Secreto(VALOR)
    assert a != b
    assert len({a, b}) == 2


def test_no_se_puede_agregar_atributos() -> None:
    s = Secreto(VALOR)
    with pytest.raises(AttributeError):
        s.valor = VALOR  # type: ignore[attr-defined]
