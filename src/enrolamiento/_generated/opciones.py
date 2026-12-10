# Generado por tools/generate.py desde contract/catalog.json. No editar.
"""Las opciones de una llamada y lo que los grupos necesitan del cliente."""

from collections.abc import Mapping
from typing import Protocol, TypedDict

from enrolamiento._nucleo.operacion import Operacion


class OpcionesDeLlamada(TypedDict, total=False):
    """Las opciones de una sola llamada (guía 1): pisan las del cliente."""

    timeout_ms: int
    """Tope total de cada intento, en milisegundos."""
    max_reintentos: int
    """Cuántas veces, como máximo, se reintenta lo que el contrato deja reintentar."""
    cabeceras: Mapping[str, str]
    """Cabeceras HTTP que se agregan al pedido."""


class Ejecutor(Protocol):
    """Lo que un grupo necesita del cliente: ejecutar una operación."""

    def ejecutar(
        self,
        operacion: Operacion,
        params: Mapping[str, object],
        opciones: OpcionesDeLlamada | None,
        /,
    ) -> object:
        """Valida, envía y devuelve la respuesta decodificada (None sin cuerpo)."""
        ...
