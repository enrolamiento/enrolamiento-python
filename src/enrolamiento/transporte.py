"""El contrato del transporte: lo que implementa quien quiere usar otro cliente HTTP (`requests`, `httpx2`, `httpx`).

El SDK arma el pedido completo (método, URL, cabeceras con la credencial, cuerpo) y se lo pasa a `enviar`. El
transporte devuelve la respuesta cruda, sea cual sea el status, o lanza `FallaDeRed` si no llegó respuesta. No sigue
redirecciones y no reintenta: los reintentos son del SDK.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol

__all__ = ["FallaDeRed", "Respuesta", "Transporte"]


@dataclass(frozen=True, slots=True)
class Respuesta:
    """Una respuesta HTTP, cualquiera sea su status. Las claves de `cabeceras` van en minúsculas."""

    status: int
    cabeceras: Mapping[str, str]
    cuerpo: bytes = field(repr=False)


class FallaDeRed(Exception):
    """No llegó respuesta.

    `tiempo_agotado`: venció el tope del intento. `pudo_enviarse`: la API pudo recibir el pedido (falso solo si es
    seguro que no salió nada, como un DNS que no resuelve o una conexión rechazada). El SDK la convierte en
    `ErrorDeConexion`; el mensaje de esta excepción no se muestra. `motivo="tls"` dice que falló la verificación del
    certificado del servidor: el SDK lo explica en el mensaje.
    """

    def __init__(
        self, *, tiempo_agotado: bool, pudo_enviarse: bool, motivo: Literal["tls"] | None = None
    ) -> None:
        super().__init__("falla de red")
        self.tiempo_agotado = tiempo_agotado
        self.pudo_enviarse = pudo_enviarse
        self.motivo = motivo


class Transporte(Protocol):
    """Envía un pedido y devuelve la respuesta cruda.

    `cabeceras` trae la credencial: no se registra ni se guarda. `timeout_s` es el tope total del intento, incluida la
    lectura del cuerpo.
    """

    def enviar(
        self,
        *,
        metodo: str,
        url: str,
        cabeceras: Sequence[tuple[str, str]],
        cuerpo: bytes | None,
        timeout_s: float,
    ) -> Respuesta: ...
