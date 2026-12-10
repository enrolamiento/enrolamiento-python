"""Lo que el núcleo necesita saber de una operación.

`_generated/operaciones.py` crea una `Operacion` por `operationId`, con los valores de `contract/catalog.json` tal
cual (los textos `ambiente` y `cuerpo` usan los valores del catálogo). Es la misma forma que `Interno/Operacion.php`
del SDK de PHP.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class Parametro:
    requerido: bool
    tipo: Mapping[str, object]
    """El `tipo` del catálogo, tal cual (`{"t": "texto"}`, `{"t": "enum", "nombre": "Ambiente"}`, ...)."""


@dataclass(frozen=True, slots=True)
class Reintentable:
    automatico: tuple[str, ...]
    manual: tuple[str, ...]
    nunca: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Operacion:
    id: str
    grupo: tuple[str, ...]
    nombre: str
    metodo: str
    ruta: str
    en_ruta: tuple[str, ...]
    en_query: tuple[str, ...]
    en_cabecera: Mapping[str, str]
    en_cuerpo: tuple[str, ...]
    cuerpo: Literal["plano", "ninguno"]
    idempotente: bool
    irreversible: bool
    ambiente: Literal["query", "ruta", "no"]
    ambiente_obligatorio: bool
    query_fija: Mapping[str, str]
    reintentable: Reintentable
    parametros: Mapping[str, Parametro]
