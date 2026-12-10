"""Jerarquía de errores de la guía 5 (`GUIDELINES.md` de sdk-conformance).

Los constructores reciben todo por nombre: agregar un campo no rompe. Ningún error del SDK se lanza
dentro de un bloque `except` (ver CONTRIBUTING, «Secretos»): no traen `__cause__` ni `__context__`.
"""

from __future__ import annotations

from collections.abc import Mapping
from urllib.parse import quote

__all__ = [
    "EnrolamientoError",
    "ErrorDeApi",
    "ErrorDeAutenticacion",
    "ErrorDeConexion",
    "ErrorDeConfiguracion",
    "ErrorDeFirma",
    "ErrorDeFramework",
    "ErrorDeLimite",
    "ErrorDeNegocio",
    "ErrorDeTiempoAgotado",
]

_GUIA_DE_ERRORES = "https://developers.enrolamiento.cl/docs/errores-y-reintentos/"
_MENSAJE_POR_OMISION = "La API respondió con un error sin mensaje."
_BLANCO_DE_LA_GUIA = " \t\n\r\v\f"


class EnrolamientoError(Exception):
    """La raíz: todo lo que lanza el SDK hereda de esta clase."""


class ErrorDeConfiguracion(EnrolamientoError):
    """El SDK no pudo armar el pedido y no llamó a la API."""


class ErrorDeFirma(EnrolamientoError):
    """Un webhook no pasó la verificación."""


class ErrorDeConexion(EnrolamientoError):
    """No llegó respuesta: falló la red o venció `timeout_ms` (`tiempo_agotado`)."""

    operacion: str | None
    tiempo_agotado: bool

    def __init__(self, *, operacion: str | None, tiempo_agotado: bool, detalle: str | None = None) -> None:
        if detalle is None:
            detalle = (
                "se agotó el tiempo de espera sin respuesta de la API. La API pudo recibir el pedido: "
                "consulte su estado antes de repetirlo."
                if tiempo_agotado
                else "falló la conexión con la API y no llegó respuesta. La API pudo recibir el pedido: "
                "consulte su estado antes de repetirlo."
            )
        super().__init__(detalle[:1].upper() + detalle[1:] if operacion is None else f"{operacion}: {detalle}")
        self.operacion = operacion
        self.tiempo_agotado = tiempo_agotado


class ErrorDeApi(EnrolamientoError):
    """La API respondió con un status que no es 2xx, o con un 2xx cuyo cuerpo no es JSON."""

    status: int
    codigo: str | None
    subcodigo: str | None
    mensaje: str
    reintentable: str | None
    operacion: str
    url_de_ayuda: str
    cabeceras: dict[str, str]
    cuerpo: str

    def __init__(
        self,
        *,
        operacion: str,
        status: int,
        codigo: str | None,
        subcodigo: str | None,
        mensaje: str,
        reintentable: str | None,
        cabeceras: Mapping[str, str],
        cuerpo: str,
    ) -> None:
        if mensaje.strip(_BLANCO_DE_LA_GUIA) == "":
            mensaje = _MENSAJE_POR_OMISION
        con_codigo = "" if codigo is None else " " + codigo + ("" if subcodigo is None else ":" + subcodigo)
        super().__init__(f"{operacion} (HTTP {status}){con_codigo}: {mensaje}")
        self.status = status
        self.codigo = codigo
        self.subcodigo = subcodigo
        self.mensaje = mensaje
        self.reintentable = reintentable
        self.operacion = operacion
        self.url_de_ayuda = (
            _GUIA_DE_ERRORES if codigo is None else _GUIA_DE_ERRORES + "#error-" + quote(codigo, safe="")
        )
        self.cabeceras = {k.lower(): v for k, v in cabeceras.items()}
        self.cuerpo = cuerpo


class ErrorDeNegocio(ErrorDeApi):
    """Un rechazo de negocio, con código o sin él; también lo que no calza en las otras familias."""


class ErrorDeAutenticacion(ErrorDeApi):
    """HTTP 401."""


class ErrorDeLimite(ErrorDeApi):
    """HTTP 409 sin `X-Codigo-Error`."""

    reintentar_en_ms: int = 60000


class ErrorDeTiempoAgotado(ErrorDeApi):
    """HTTP 504 sin `X-Codigo-Error`. El pedido puede seguir en curso."""


class ErrorDeFramework(ErrorDeApi):
    """Cuerpo JSON con `Message` de texto."""
