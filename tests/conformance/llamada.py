"""Corre un caso de los vectores por la API pública: crea el cliente con un transporte simulado, traduce los nombres
de Node a los de Python (decisión 12 de la guía) y llama al método del grupo.

- `entrada.metodo` es el método de Node (`caf.anulacionMasivaAnular`): los grupos van tal cual y el método pasa de
  camelCase a snake_case (`anulacion_masiva_anular`).
- Un parámetro de cabecera viene por su clave de `enCabecera` del catálogo (`consultarSii`); en Python se llama como
  la cabecera en snake_case (`consultar_sii`). Se traduce por la cabecera HTTP, que es la misma en los dos.
"""

# pyright: reportPrivateUsage=false
# (las pruebas crean el cliente con `_para_pruebas`)

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Final, cast
from urllib.parse import parse_qsl, urlsplit

from vectores import cabeceras, cuerpo, operaciones

from enrolamiento import ClienteEnrolamiento, EnrolamientoError
from enrolamiento._generated.operaciones import OPERACIONES
from enrolamiento.transporte import FallaDeRed, Respuesta

__all__ = [
    "APIKEY",
    "USUARIO",
    "PedidoVisto",
    "Resultado",
    "TransporteFalso",
    "llamar",
    "respuesta_simulada",
]

USUARIO: Final = "11111111-1"
APIKEY: Final = "apikey-de-prueba"
_CATALOGO = operaciones()
_MAYUSCULA = re.compile(r"[A-Z]", re.ASCII)


@dataclass(frozen=True, slots=True)
class PedidoVisto:
    metodo: str
    url: str
    cabeceras: tuple[tuple[str, str], ...]
    cuerpo: bytes | None
    timeout_s: float

    @property
    def ruta(self) -> str:
        return urlsplit(self.url).path

    @property
    def query_cruda(self) -> str:
        return urlsplit(self.url).query

    def query(self) -> dict[str, str]:
        return dict(parse_qsl(self.query_cruda, keep_blank_values=True, strict_parsing=self.query_cruda != ""))

    def query_codificada(self) -> dict[str, str]:
        """De nombre a valor, sin decodificar: la query partida en `&` y cada par en el primer `=`."""
        resultado: dict[str, str] = {}
        for par in [] if self.query_cruda == "" else self.query_cruda.split("&"):
            nombre, _, valor = par.partition("=")
            resultado[nombre] = valor
        return resultado

    def cabecera(self, nombre: str) -> str | None:
        valores = [v for n, v in self.cabeceras if n.lower() == nombre.lower()]
        assert len(valores) <= 1, f"la cabecera {nombre} va {len(valores)} veces"
        return valores[0] if valores else None


@dataclass(slots=True)
class TransporteFalso:
    """Devuelve `respuestas` en orden, una por intento (una excepción se lanza). Anota cada pedido."""

    respuestas: Sequence[Respuesta | BaseException]
    pedidos: list[PedidoVisto] = field(default_factory=list[PedidoVisto])

    def enviar(
        self,
        *,
        metodo: str,
        url: str,
        cabeceras: Sequence[tuple[str, str]],
        cuerpo: bytes | None,
        timeout_s: float,
    ) -> Respuesta:
        self.pedidos.append(PedidoVisto(metodo, url, tuple(cabeceras), cuerpo, timeout_s))
        assert len(self.pedidos) <= len(self.respuestas), "el SDK pidió más intentos que las respuestas simuladas"
        respuesta = self.respuestas[len(self.pedidos) - 1]
        if isinstance(respuesta, BaseException):
            raise respuesta
        return respuesta


@dataclass(frozen=True, slots=True)
class Resultado:
    pedidos: list[PedidoVisto]
    datos: object
    error: EnrolamientoError | None


def respuesta_simulada(crudo: Mapping[str, object]) -> Respuesta | FallaDeRed:
    """Una respuesta de los vectores: `{"red": true}` es una falla de red, sin respuesta."""
    if crudo.get("red") is True:
        return FallaDeRed(tiempo_agotado=False, pudo_enviarse=True)
    return Respuesta(
        status=cast("int", crudo["status"]),
        cabeceras={k.lower(): v for k, v in cabeceras(crudo).items()},
        cuerpo=cuerpo(crudo),
    )


def _snake(nombre: str) -> str:
    return _MAYUSCULA.sub(lambda m: "_" + m.group(0).lower(), nombre)


def _metodo(cliente: ClienteEnrolamiento, de_node: str) -> Callable[..., object]:
    *grupos, metodo = de_node.split(".")
    actual: object = cliente
    for grupo in grupos:
        actual = getattr(actual, grupo)
    return cast("Callable[..., object]", getattr(actual, _snake(metodo)))


def _params_en_python(operacion: str, params: Mapping[str, object]) -> dict[str, object]:
    """Traduce los parámetros de cabecera del catálogo (`consultarSii`) a su nombre en Python (`consultar_sii`)."""
    por_cabecera = {cabecera: nombre for nombre, cabecera in OPERACIONES[operacion].en_cabecera.items()}
    del_catalogo = {nombre: por_cabecera[cabecera] for nombre, cabecera in _CATALOGO[operacion].en_cabecera.items()}
    return {del_catalogo.get(nombre, nombre): valor for nombre, valor in params.items()}


def llamar(
    entrada: Mapping[str, object],
    respuestas: Sequence[Respuesta | BaseException],
    *,
    ambiente: object = None,
    opciones_del_cliente: Mapping[str, object] | None = None,
    opciones_de_llamada: Mapping[str, object] | None = None,
) -> Resultado:
    """Crea el cliente (con las credenciales fijas, nunca el entorno) y llama al método de `entrada` con sus
    `params`. Un error del SDK, al crear el cliente o al llamar, queda en `error`; las esperas no esperan."""
    transporte = TransporteFalso(respuestas)
    operacion = cast("str", entrada["operacion"])
    params = _params_en_python(operacion, cast("dict[str, object]", entrada["params"]))
    try:
        cliente = ClienteEnrolamiento._para_pruebas(
            transporte=transporte,
            dormir=lambda _ms: None,
            azar=lambda: 0.5,
            usuario=USUARIO,
            apikey=APIKEY,
            ambiente=ambiente,  # type: ignore[arg-type]
            **cast("dict[str, object]", dict(opciones_del_cliente or {})),  # type: ignore[arg-type]
        )
        datos = _metodo(cliente, cast("str", entrada["metodo"]))(opciones=opciones_de_llamada, **params)
    except EnrolamientoError as e:
        return Resultado(transporte.pedidos, None, e)
    return Resultado(transporte.pedidos, datos, None)
