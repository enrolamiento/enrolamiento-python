"""El transporte por omisión, con `urllib.request` de la biblioteca estándar: cero dependencias.

Cómo está armado, y por qué:

- **Sin redirecciones.** El `OpenerDirector` se arma a mano, sin `HTTPRedirectHandler`: un 3xx se devuelve como
  cualquier otra respuesta y `Authorization` nunca viaja a otro host. Tampoco lleva `HTTPErrorProcessor`, así que
  urllib no lanza `HTTPError` por un status que no es 2xx: todo status vuelve por el mismo camino, con su cuerpo. Si
  aun así llegara un `HTTPError`, su cuerpo se lee igual.
- **Proxies del entorno.** Lleva `ProxyHandler()`, que lee `HTTPS_PROXY`/`HTTP_PROXY` (y, fuera de Linux, la
  configuración del sistema) al crear el transporte, y `NO_PROXY` en cada pedido.
- **Solo `http` y `https`.** TLS siempre verificado, con `ssl.create_default_context()`. Un certificado que no se
  puede verificar es `FallaDeCertificado`, para que el núcleo dé un mensaje útil (en macOS, el «Install
  Certificates.command» de python.org).
- **Tope total por intento** (`timeout_s`), con `time.monotonic()`: el tiempo de espera del socket se fija en lo que
  queda antes de conectar, antes del TLS, antes de cada envío y antes de cada lectura (también la de la línea de
  estado y las cabeceras), y el cuerpo se lee por partes de tamaño fijo comprobando el reloj. Un servidor que gotea
  bytes no estira el tope. **La resolución de nombres (DNS) queda fuera:** `socket.getaddrinfo` no se puede
  interrumpir desde la biblioteca estándar.
- **Fallas.** Toda excepción de urllib, `http.client`, `ssl` o `socket` se convierte en `FallaDeRed`, que se lanza
  fuera del `except` (sin `__cause__` ni `__context__`). `pudo_enviarse` es falso solo si ningún byte del pedido llegó
  al socket de la API (DNS que no resuelve, conexión rechazada, TLS que falla, el `CONNECT` de un proxy rechazado).
- **Hilos.** Un transporte se comparte entre hilos: no guarda nada por pedido (cada pedido arma su conexión).
  No reutiliza conexiones (urllib abre una por pedido).
- **Secretos.** Mientras dura el pedido, las cabeceras (con la credencial) viven en variables internas de urllib y
  `http.client`; eso no se puede evitar. El marco de `enviar` las suelta antes de lanzar una falla.

Las cabeceras de la respuesta van con el nombre en minúsculas (ASCII); si una se repite, sus valores se unen con
`", "`. Los valores quedan como los da `http.client` (bytes leídos como latin-1).
"""

from __future__ import annotations

import http.client
import io
import socket
import ssl
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from email.message import Message
from typing import TYPE_CHECKING, Protocol, cast
from urllib.parse import urlsplit

from enrolamiento.transporte import FallaDeRed, Respuesta

if TYPE_CHECKING:
    from _typeshed import WriteableBuffer

__all__ = ["FallaDeCertificado", "TransporteUrllib"]

_TAMANO_DE_PARTE = 64 * 1024
_ESQUEMAS = ("http", "https")
_A_MINUSCULAS = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


class FallaDeCertificado(FallaDeRed):
    """No se pudo verificar el certificado TLS de la API. No se envió el pedido (`pudo_enviarse` es falso)."""

    def __init__(self) -> None:
        super().__init__(tiempo_agotado=False, pudo_enviarse=False, motivo="tls")


class _TopeVencido(TimeoutError):
    """Venció el tope del intento entre dos operaciones del socket."""


@dataclass(slots=True)
class _Estado:
    """Lo de un solo pedido: el tope y si algún byte del pedido llegó al socket de la API."""

    limite: float
    enviado: bool = False

    def restante(self) -> float:
        queda = self.limite - time.monotonic()
        if queda <= 0:
            raise _TopeVencido
        return queda


class _LectorConTope(io.RawIOBase):
    """Lee del socket fijando, antes de cada lectura, el tiempo de espera en lo que queda del tope."""

    def __init__(self, sock: socket.socket, estado: _Estado) -> None:
        super().__init__()
        self._crudo = sock.makefile("rb", buffering=0)
        self._sock = sock
        self._estado = estado

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: WriteableBuffer, /) -> int | None:
        self._sock.settimeout(self._estado.restante())
        return self._crudo.readinto(buffer)

    def close(self) -> None:
        if not self.closed:
            self._crudo.close()
        super().close()


class _SocketConTope:
    """Envuelve el socket ya conectado (y con TLS) que `http.client` usa para el pedido."""

    __slots__ = ("_estado", "_sock")

    def __init__(self, sock: socket.socket, estado: _Estado) -> None:
        self._sock = sock
        self._estado = estado

    def sendall(self, datos: bytes, /) -> None:
        self._sock.settimeout(self._estado.restante())
        self._estado.enviado = True
        self._sock.sendall(datos)

    def makefile(self, mode: str = "rb", *_args: object, **_kwargs: object) -> io.BufferedReader:
        return io.BufferedReader(_LectorConTope(self._sock, self._estado))

    def close(self) -> None:
        self._sock.close()

    def __getattr__(self, nombre: str) -> object:
        return getattr(self._sock, nombre)


class _ConexionConTope(http.client.HTTPConnection):
    """Fija el tiempo de espera en lo que queda del tope antes de conectar y, ya conectado, antes del TLS."""

    # Lo pone `_fabrica` apenas crea la conexión: `HTTPSConnection.__init__` no deja pasarlo por el constructor.
    estado: _Estado  # pyright: ignore[reportUninitializedInstanceVariable]

    def connect(self) -> None:
        self.timeout = self.estado.restante()
        super().connect()
        self.sock.settimeout(self.estado.restante())


class _ConexionHttp(_ConexionConTope):
    def connect(self) -> None:
        super().connect()
        self.sock = cast(socket.socket, _SocketConTope(self.sock, self.estado))


class _ConexionHttps(http.client.HTTPSConnection, _ConexionConTope):
    # MRO: _ConexionHttps → HTTPSConnection → _ConexionConTope → HTTPConnection. `HTTPSConnection.connect` llama a
    # `_ConexionConTope.connect` (TCP y túnel del proxy), que fija el tope; recién entonces negocia TLS.
    def connect(self) -> None:
        super().connect()
        self.sock = cast(socket.socket, _SocketConTope(self.sock, self.estado))


class _Pedido(urllib.request.Request):
    def __init__(self, url: str, *, metodo: str, cuerpo: bytes | None, estado: _Estado) -> None:
        super().__init__(url, data=cuerpo, method=metodo)
        self.estado = estado


def _fabrica(req: urllib.request.Request, contexto: ssl.SSLContext | None) -> Callable[..., http.client.HTTPConnection]:
    """Lo que `do_open` llama para crear la conexión de este pedido, ya con su tope. Sin `contexto`, HTTP."""
    estado = req.estado if isinstance(req, _Pedido) else _Estado(time.monotonic() + (req.timeout or 60.0))

    def crear(
        host: str,
        /,
        *,
        port: int | None = None,
        timeout: float | None = None,
        source_address: tuple[str, int] | None = None,
        blocksize: int = 8192,
    ) -> http.client.HTTPConnection:
        conexion: _ConexionConTope
        if contexto is None:
            conexion = _ConexionHttp(host, port, timeout, source_address, blocksize)
        else:
            conexion = _ConexionHttps(
                host, port, timeout=timeout, source_address=source_address, context=contexto, blocksize=blocksize
            )
        conexion.estado = estado
        return conexion

    return crear


class _ManejadorHttp(urllib.request.HTTPHandler):
    def http_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(_fabrica(req, None), req)


class _ManejadorHttps(urllib.request.HTTPSHandler):
    def __init__(self, contexto: ssl.SSLContext) -> None:
        super().__init__(context=contexto)
        self._contexto_tls = contexto

    def https_open(self, req: urllib.request.Request) -> http.client.HTTPResponse:
        return self.do_open(_fabrica(req, self._contexto_tls), req)


class _RespuestaCruda(Protocol):
    """Lo que se usa de `http.client.HTTPResponse` (y de `urllib.error.HTTPError`)."""

    @property
    def status(self) -> int | None: ...
    @property
    def headers(self) -> Message: ...
    def read(self, amt: int, /) -> bytes: ...
    def close(self) -> None: ...


class TransporteUrllib:
    """Cumple `enrolamiento.transporte.Transporte`. `contexto_ssl` reemplaza al de `ssl.create_default_context()`."""

    __slots__ = ("_abridor",)

    def __init__(self, *, contexto_ssl: ssl.SSLContext | None = None) -> None:
        abridor = urllib.request.OpenerDirector()
        abridor.addheaders = []
        for manejador in (
            urllib.request.ProxyHandler(),
            _ManejadorHttp(),
            _ManejadorHttps(contexto_ssl if contexto_ssl is not None else ssl.create_default_context()),
        ):
            abridor.add_handler(manejador)
        self._abridor = abridor

    def enviar(
        self,
        *,
        metodo: str,
        url: str,
        cabeceras: Sequence[tuple[str, str]],
        cuerpo: bytes | None,
        timeout_s: float,
    ) -> Respuesta:
        resultado = _intentar(
            abridor=self._abridor, metodo=metodo, url=url, cabeceras=cabeceras, cuerpo=cuerpo, timeout_s=timeout_s
        )
        # Lo que trae la credencial o los parámetros no queda en este marco, que va en la traza de la falla.
        del url, cabeceras, cuerpo
        if isinstance(resultado, FallaDeRed):
            raise resultado
        return resultado


def _intentar(
    *,
    abridor: urllib.request.OpenerDirector,
    metodo: str,
    url: str,
    cabeceras: Sequence[tuple[str, str]],
    cuerpo: bytes | None,
    timeout_s: float,
) -> Respuesta | FallaDeRed:
    """El pedido, o la falla que lo reemplaza. Devuelve la falla en vez de lanzarla: quien la lanza está fuera del
    `except`, y la excepción original (con sus marcos de urllib) se suelta al salir de él."""
    estado = _Estado(time.monotonic() + timeout_s)
    falla: FallaDeRed
    try:
        return _pedir(abridor=abridor, estado=estado, metodo=metodo, url=url, cabeceras=cabeceras, cuerpo=cuerpo)
    except Exception as e:  # noqa: BLE001 - el borde del transporte: nada de urllib sale sin convertir.
        falla = _falla_de(e, estado)
    return falla


def _pedir(
    *,
    abridor: urllib.request.OpenerDirector,
    estado: _Estado,
    metodo: str,
    url: str,
    cabeceras: Sequence[tuple[str, str]],
    cuerpo: bytes | None,
) -> Respuesta:
    if urlsplit(url).scheme not in _ESQUEMAS:
        raise urllib.error.URLError("esquema no admitido")
    pedido = _Pedido(url, metodo=metodo, cuerpo=cuerpo, estado=estado)
    unidas: dict[str, tuple[str, str]] = {}
    for nombre, valor in cabeceras:
        clave = nombre.translate(_A_MINUSCULAS)
        anterior = unidas.get(clave)
        unidas[clave] = (nombre, valor) if anterior is None else (anterior[0], anterior[1] + ", " + valor)
    for nombre, valor in unidas.values():
        pedido.add_unredirected_header(nombre, valor)
    del unidas

    crudo: _RespuestaCruda
    try:
        crudo = abridor.open(pedido, timeout=estado.restante())
    except urllib.error.HTTPError as e:
        # No pasa con este `OpenerDirector` (no lleva `HTTPErrorProcessor`); si pasara, la respuesta es el error.
        crudo = e
    del pedido
    try:
        status = crudo.status
        if status is None:
            raise http.client.HTTPException
        recibidas = _cabeceras(crudo.headers)
        partes: list[bytes] = []
        while True:
            estado.restante()  # el reloj, entre una parte y la siguiente
            parte = crudo.read(_TAMANO_DE_PARTE)
            if not parte:
                break
            partes.append(parte)
        # `HTTPResponse.read(n)` no avisa si la conexión se cerró antes de completar `Content-Length`: lo que falta
        # queda en `length`. Un cuerpo cortado es una falla, no una respuesta.
        faltan: object = getattr(crudo, "length", None)
        if isinstance(faltan, int) and faltan > 0:
            raise http.client.IncompleteRead(b"", faltan)
    finally:
        crudo.close()
    return Respuesta(status=status, cabeceras=recibidas, cuerpo=b"".join(partes))


def _cabeceras(mensaje: Message) -> dict[str, str]:
    recibidas: dict[str, str] = {}
    for nombre, valor in mensaje.items():
        clave = nombre.translate(_A_MINUSCULAS)
        texto = str(valor).strip(" \t")
        anterior = recibidas.get(clave)
        recibidas[clave] = texto if anterior is None else anterior + ", " + texto
    return recibidas


def _falla_de(e: Exception, estado: _Estado) -> FallaDeRed:
    causa: BaseException = e
    if isinstance(e, urllib.error.URLError) and isinstance(e.reason, BaseException):
        causa = e.reason
    if isinstance(causa, ssl.SSLCertVerificationError) and not estado.enviado:
        return FallaDeCertificado()
    tiempo_agotado = isinstance(causa, TimeoutError) or time.monotonic() >= estado.limite
    return FallaDeRed(tiempo_agotado=tiempo_agotado, pudo_enviarse=estado.enviado)
