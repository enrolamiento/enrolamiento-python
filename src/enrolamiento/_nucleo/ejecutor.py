"""El ejecutor del cliente: valida, arma, envía con los reintentos de la guía 4 y lee la respuesta.

Implementa `Ejecutor` de `_generated/opciones.py`: los grupos generados le pasan la operación, los parámetros y las
opciones de la llamada. El cliente no lo expone.

Cómo cuida los secretos (decisión 6 del spec):

- La `apikey`, el usuario, la URL base y los valores de las `cabeceras` del cliente viven en `Secreto`s. Se revelan
  dentro de `_ejecutar` y `_enviar`, cuyos marcos terminan antes de que se lance nada.
- `Authorization` se arma en `_enviar`, justo antes de llamar al transporte, y se suelta en su `finally`.
- Ningún error se lanza dentro de un `except` ni desde un marco que tenga un valor recibido: `_ejecutar` devuelve el
  error en vez de lanzarlo, y `ejecutar` lo lanza tras vaciar los parámetros (el `dict` de `**params` del método
  generado, que es suyo y de nadie más) y soltar sus variables.
"""

from __future__ import annotations

import base64
import contextlib
import random
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Final, NoReturn, cast

from enrolamiento._errores import EnrolamientoError, ErrorDeApi, ErrorDeConexion, ErrorDeConfiguracion
from enrolamiento._generated.opciones import OpcionesDeLlamada
from enrolamiento._nucleo import entorno, pedido
from enrolamiento._nucleo.clasificador import clasificar, error_2xx_no_json
from enrolamiento._nucleo.json_ import leer_cuerpo_2xx
from enrolamiento._nucleo.operacion import Operacion
from enrolamiento._nucleo.reintentos import espera_antes_de_reintentar
from enrolamiento._nucleo.secreto import Secreto, revelar
from enrolamiento._nucleo.transporte_urllib import TransporteUrllib
from enrolamiento._nucleo.validacion import Rechazo
from enrolamiento.transporte import FallaDeRed, Respuesta, Transporte

__all__ = ["Configuracion", "Ejecutor", "se_puede_codificar"]

_VARIABLE_DEL_USUARIO: Final = "ENROLAMIENTO_USUARIO"
_VARIABLE_DE_LA_APIKEY: Final = "ENROLAMIENTO_APIKEY"
_NO_SE_COPIA: Final = "El cliente no se puede copiar ni serializar: créelo de nuevo en cada proceso."

SIN_CREDENCIALES: Final = (
    "Faltan las credenciales de la API: páselas como `usuario` y `apikey` al crear el cliente, o defina "
    "ENROLAMIENTO_USUARIO y ENROLAMIENTO_APIKEY en el entorno. No se envió nada."
)
SIN_ARMAR: Final = "{op}: no se pudo armar el pedido con los parámetros y las opciones recibidos. No se envió nada."
SIN_TRANSPORTE: Final = (
    "No se pudo crear el transporte HTTP por omisión (urllib con TLS verificado). No se envió nada: revise la "
    "instalación de Python y sus certificados, o pase su propio `transporte`."
)
FALLA_DEL_TRANSPORTE: Final = (
    "el envío del pedido falló sin una respuesta de la API; el detalle no se muestra porque puede traer la URL o las "
    "credenciales. La API pudo recibir el pedido: consulte su estado antes de repetirlo."
)
RESPUESTA_INVALIDA: Final = (
    "el transporte devolvió algo que no es una `enrolamiento.transporte.Respuesta` (status entero, cabeceras de texto "
    "y cuerpo en bytes). La API pudo recibir el pedido: consulte su estado antes de repetirlo."
)
NO_SE_ENVIO: Final = (
    "no se pudo conectar con la API y no se envió nada. Revise la conexión, la URL base y, si usa uno, el proxy "
    "(HTTPS_PROXY y NO_PROXY)."
)
CERTIFICADO: Final = (
    "no se pudo verificar el certificado TLS de la API y no se envió nada. Si usa el Python de python.org en macOS, "
    "ejecute «Install Certificates.command» (en la carpeta de su versión de Python, dentro de Aplicaciones); si hay un "
    "proxy que inspecciona TLS, agregue su certificado raíz al almacén del sistema."
)


@dataclass(frozen=True, slots=True)
class _Exito:
    datos: object


@dataclass(frozen=True, slots=True)
class _SinRespuesta:
    """Lo que queda de una falla del transporte: sus campos, sin la excepción (ni sus marcos)."""

    tiempo_agotado: bool
    detalle: str | None


class Configuracion:
    """Las opciones del cliente, ya validadas. Lo que puede ser secreto va en un `Secreto`."""

    __slots__ = (
        "ambiente",
        "apikey",
        "cabeceras",
        "espera_maxima_ms",
        "max_reintentos",
        "timeout_ms",
        "transporte",
        "url_base",
        "url_base_visible",
        "usuario",
    )

    def __init__(
        self,
        *,
        usuario: Secreto | None,
        apikey: Secreto | None,
        ambiente: int | None,
        url_base: Secreto,
        url_base_visible: str,
        timeout_ms: int,
        max_reintentos: int,
        espera_maxima_ms: int,
        cabeceras: tuple[tuple[str, Secreto], ...],
        transporte: Transporte | None,
    ) -> None:
        self.usuario = usuario
        self.apikey = apikey
        self.ambiente = ambiente
        self.url_base = url_base
        self.url_base_visible = url_base_visible
        """La URL base para `repr`: la de omisión o la del sandbox tal cual; otra, `[otra]`."""
        self.timeout_ms = timeout_ms
        self.max_reintentos = max_reintentos
        self.espera_maxima_ms = espera_maxima_ms
        self.cabeceras = cabeceras
        self.transporte = transporte

    def __reduce_ex__(self, protocolo: object, /) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)


def _dormir(ms: int) -> None:
    if ms > 0:
        time.sleep(ms / 1000)


class Ejecutor:
    """Cumple `enrolamiento._generated.opciones.Ejecutor`. Uno por cliente; se comparte entre hilos."""

    __slots__ = ("_azar", "_candado", "_config", "_dormir", "_listo")

    def __init__(
        self,
        config: Configuracion,
        *,
        dormir: Callable[[int], None] | None = None,
        azar: Callable[[], float] | None = None,
    ) -> None:
        self._config = config
        self._dormir: Callable[[int], None] = _dormir if dormir is None else dormir
        self._azar: Callable[[], float] = random.random if azar is None else azar
        self._candado = threading.Lock()
        self._listo = False

    @property
    def config(self) -> Configuracion:
        return self._config

    def __reduce_ex__(self, protocolo: object, /) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def ejecutar(
        self,
        operacion: Operacion,
        params: Mapping[str, object],
        opciones: OpcionesDeLlamada | None,
        /,
    ) -> object:
        """Valida, envía y devuelve la respuesta decodificada (`None` sin datos). Lanza `ErrorDeConfiguracion` sin
        enviar nada, o `ErrorDeApi`/`ErrorDeConexion` tras los reintentos."""
        resultado = self._ejecutar(operacion, params, cast("Mapping[str, object] | None", opciones))
        if isinstance(resultado, _Exito):
            return resultado.datos
        # Los parámetros no quedan en los marcos de la traza: el de este método y el del método generado, que tiene
        # el mismo `dict` de `**params`.
        if isinstance(params, dict):
            params.clear()
        del params, opciones
        raise resultado

    def _ejecutar(
        self, op: Operacion, params: Mapping[str, object], opciones: Mapping[str, object] | None
    ) -> _Exito | EnrolamientoError:
        """El pedido completo. Nunca lanza un error del SDK: lo devuelve, para que se lance desde `ejecutar`."""
        armado: pedido.Pedido | None = None
        credenciales: tuple[Transporte, Secreto, Secreto] | None = None
        mensaje: str | None = None
        try:
            pedido.rechazar_desconocidas(op, params, opciones)
            credenciales = self._preparar()
            if credenciales is not None:
                armado = self._armar(op, params, opciones)
        except Rechazo as rechazo:
            mensaje = rechazo.mensaje
        except Exception:  # noqa: BLE001 — lo ajeno no se copia (guía 6): podría traer un valor.
            mensaje = SIN_ARMAR.format(op=op.id)
        if mensaje is not None:
            return ErrorDeConfiguracion(mensaje)
        if credenciales is None or armado is None:
            return _error_de_preparacion(self._config)
        return self._intentos(op, armado, *credenciales)

    def _preparar(self) -> tuple[Transporte, Secreto, Secreto] | None:
        """Las credenciales y el transporte. En el primer pedido, bajo un candado y una sola vez: las credenciales que
        faltan se leen del entorno (guía 8) y se crea el transporte por omisión. Sin credenciales, `None` (y se
        vuelve a intentar en el pedido siguiente)."""
        config = self._config
        if not self._listo:
            with self._candado:
                if not self._listo:
                    self._listo = _completar(config)
        if not self._listo or config.transporte is None or config.usuario is None or config.apikey is None:
            return None
        return config.transporte, config.usuario, config.apikey

    def _armar(
        self, op: Operacion, params: Mapping[str, object], opciones: Mapping[str, object] | None
    ) -> pedido.Pedido:
        config = self._config
        return pedido.armar(
            op,
            params,
            opciones,
            ambiente_del_cliente=config.ambiente,
            url_base=revelar(config.url_base),
            cabeceras_del_cliente=[(nombre, revelar(valor)) for nombre, valor in config.cabeceras],
            timeout_ms=config.timeout_ms,
            max_reintentos=config.max_reintentos,
        )

    def _intentos(
        self, op: Operacion, armado: pedido.Pedido, transporte: Transporte, usuario: Secreto, apikey: Secreto
    ) -> _Exito | EnrolamientoError:
        """El ciclo de la guía 4. Un 2xx que no es JSON se devuelve sin pasar por los reintentos: la operación pudo
        realizarse (`caf_v1_descargar` pudo timbrar folios)."""
        intento = 0
        while True:
            intento += 1
            recibido = _enviar(transporte, armado, usuario, apikey)
            error: ErrorDeApi | ErrorDeConexion
            if isinstance(recibido, _SinRespuesta):
                error = ErrorDeConexion(
                    operacion=op.id, tiempo_agotado=recibido.tiempo_agotado, detalle=recibido.detalle
                )
            elif 200 <= recibido.status <= 299:
                lectura = leer_cuerpo_2xx(recibido.cuerpo)
                if lectura.tipo == "no_json":
                    return error_2xx_no_json(
                        operacion=op.id, status=recibido.status, cabeceras=recibido.cabeceras, texto=lectura.texto
                    )
                return _Exito(lectura.datos)
            else:
                error = clasificar(
                    operacion=op.id, status=recibido.status, cabeceras=recibido.cabeceras, cuerpo=recibido.cuerpo
                )
            espera = espera_antes_de_reintentar(
                operacion=op,
                resultado=error,
                intento=intento,
                max_reintentos=armado.max_reintentos,
                espera_maxima_ms=self._config.espera_maxima_ms,
                azar=self._azar,
            )
            if espera is None:
                return error
            self._dormir(espera)


def _completar(config: Configuracion) -> bool:
    """Lo que se hace una vez, bajo el candado: las credenciales del entorno y el transporte por omisión."""
    if config.usuario is None:
        config.usuario = _desde_el_entorno(_VARIABLE_DEL_USUARIO)
    if config.apikey is None:
        config.apikey = _desde_el_entorno(_VARIABLE_DE_LA_APIKEY)
    if config.transporte is None:
        config.transporte = _transporte_por_omision()
    return _tiene_valor(config.usuario) and _tiene_valor(config.apikey) and config.transporte is not None


def _tiene_valor(credencial: Secreto | None) -> bool:
    """Una credencial vacía cuenta como que falta (y una vacía en las opciones no se completa desde el entorno)."""
    return credencial is not None and revelar(credencial) != ""


def _desde_el_entorno(variable: str) -> Secreto | None:
    """El valor de `variable`, o `None` si falta, está vacía o no se puede codificar (un surrogate que no viene de
    `surrogateescape`, que no puede darse en un entorno POSIX)."""
    valor = entorno.leer(variable)
    if valor is None or valor == "" or not se_puede_codificar(valor):
        return None
    return Secreto(valor)


def se_puede_codificar(texto: str) -> bool:
    """Si `texto` se codifica en UTF-8 con `surrogateescape`: los bytes de un entorno POSIX que no son UTF-8 vuelven
    a ser los mismos bytes."""
    codificado = False
    with contextlib.suppress(UnicodeEncodeError):
        texto.encode("utf-8", "surrogateescape")
        codificado = True
    return codificado


def _transporte_por_omision() -> Transporte | None:
    transporte: Transporte | None = None
    # Lo que falle se informa con un texto fijo, desde afuera.
    with contextlib.suppress(Exception):
        transporte = TransporteUrllib()
    return transporte


def _error_de_preparacion(config: Configuracion) -> ErrorDeConfiguracion:
    if not _tiene_valor(config.usuario) or not _tiene_valor(config.apikey):
        return ErrorDeConfiguracion(SIN_CREDENCIALES)
    return ErrorDeConfiguracion(SIN_TRANSPORTE)


def _enviar(
    transporte: Transporte, armado: pedido.Pedido, usuario: Secreto, apikey: Secreto
) -> Respuesta | _SinRespuesta:
    """Un intento. Devuelve la respuesta, o lo que queda de la falla (nunca la excepción, que tiene en sus marcos las
    cabeceras y la URL). `Authorization` se arma aquí, en el último momento, y se suelta al salir."""
    cabeceras = (*armado.cabeceras, ("Authorization", _basic(usuario, apikey)))
    falla: FallaDeRed | None = None
    ajena = False
    respuesta: object = None
    try:
        respuesta = transporte.enviar(
            metodo=armado.metodo,
            url=armado.url,
            cabeceras=cabeceras,
            cuerpo=armado.cuerpo,
            timeout_s=armado.timeout_ms / 1000,
        )
    except FallaDeRed as e:
        falla = e
    except Exception:  # noqa: BLE001 — lo que lanza un transporte inyectado no se copia: puede traer la URL o la clave
        ajena = True
    finally:
        del cabeceras
    if falla is not None:
        sin_respuesta = _de_la_falla(falla)
        # La falla tiene su traza, con los marcos del transporte: no se guarda.
        falla.__traceback__ = None
        return sin_respuesta
    if ajena:
        return _SinRespuesta(tiempo_agotado=False, detalle=FALLA_DEL_TRANSPORTE)
    if not _es_respuesta(respuesta):
        return _SinRespuesta(tiempo_agotado=False, detalle=RESPUESTA_INVALIDA)
    return cast("Respuesta", respuesta)


def _de_la_falla(falla: FallaDeRed) -> _SinRespuesta:
    if falla.tiempo_agotado:
        return _SinRespuesta(tiempo_agotado=True, detalle=None)
    if not falla.pudo_enviarse:
        return _SinRespuesta(tiempo_agotado=False, detalle=CERTIFICADO if falla.motivo == "tls" else NO_SE_ENVIO)
    return _SinRespuesta(tiempo_agotado=False, detalle=None)


def _es_respuesta(respuesta: object) -> bool:
    status: object = getattr(respuesta, "status", None)
    cabeceras: object = getattr(respuesta, "cabeceras", None)
    cuerpo: object = getattr(respuesta, "cuerpo", None)
    if type(status) is not int or not isinstance(cuerpo, bytes) or not isinstance(cabeceras, Mapping):
        return False
    return all(
        isinstance(nombre, str) and isinstance(valor, str)
        for nombre, valor in cast("Mapping[object, object]", cabeceras).items()
    )


def _basic(usuario: Secreto, apikey: Secreto) -> str:
    """`Basic` con `usuario:apikey` en base64 (guía 8)."""
    return "Basic " + base64.b64encode(
        (revelar(usuario) + ":" + revelar(apikey)).encode("utf-8", "surrogateescape")
    ).decode("ascii")
