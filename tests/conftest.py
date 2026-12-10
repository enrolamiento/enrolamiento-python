"""Lo común a todas las pruebas.

mutmut corre pytest varias veces en el mismo proceso (`pytest.main`): una para saber qué prueba toca qué función, y
después cada mutante en un proceso hijo del primero. pytest guarda los ids que ya calculó de cada
`@pytest.mark.parametrize(..., ids=...)` en la marca (`_param_ids_generated`) y, en la sesión siguiente, los vuelve a
escapar: `minúsculas` → `min\\xfasculas` → `min\\\\xfasculas`. El nombre que mutmut anotó en la primera corrida ya no
se encuentra en la siguiente, y el mutante queda como «sospechoso» en vez de muerto o vivo. Al empezar cada sesión se
borran esos ids guardados, para que pytest los calcule de nuevo desde los originales. En una corrida normal de pytest
no hay nada que borrar.

No se vuelven a importar los módulos de prueba: algunos llaman al SDK al importarse (para armar sus casos), y bajo un
mutante esa llamada rompería la recolección en vez de la prueba.
"""

from __future__ import annotations

import sys
from collections.abc import Iterator
from pathlib import Path
from typing import cast

import pytest

_PRUEBAS = Path(__file__).resolve().parent


def _con_marcas(modulo: object) -> Iterator[object]:
    """Las funciones y clases de un módulo de prueba, y los métodos de esas clases."""
    for objeto in list(vars(modulo).values()):
        yield objeto
        if isinstance(objeto, type):
            yield from list(vars(objeto).values())


def pytest_configure(config: pytest.Config) -> None:
    del config
    for modulo in list(sys.modules.values()):
        archivo = getattr(modulo, "__file__", None)
        if not isinstance(archivo, str) or not Path(archivo).resolve().is_relative_to(_PRUEBAS):
            continue
        for objeto in _con_marcas(modulo):
            marcas: object = getattr(objeto, "pytestmark", None)
            if not isinstance(marcas, list):
                continue
            for marca in cast("list[object]", marcas):
                origen: object = getattr(marca, "_param_ids_from", None)
                if origen is not None and getattr(origen, "_param_ids_generated", None) is not None:
                    object.__setattr__(origen, "_param_ids_generated", None)
