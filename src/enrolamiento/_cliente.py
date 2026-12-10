"""`ClienteEnrolamiento`, el cliente de la API (guía 1).

Las operaciones están en sus grupos, como atributos de solo lectura: `cliente.caf.descargar(...)`,
`cliente.certificaciones.v1.consultar(...)`. Los grupos y sus métodos salen de `_generated/grupos.py`; el trabajo de
cada pedido lo hace `_nucleo/ejecutor.py`.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import ClassVar, Final, NoReturn, Self

from enrolamiento._errores import ErrorDeConfiguracion
from enrolamiento._generated.grupos import GruposDelCliente
from enrolamiento._generated.operaciones import VERSION_DEL_CONTRATO as _VERSION_DEL_CONTRATO
from enrolamiento._nucleo import validacion
from enrolamiento._nucleo.ejecutor import Configuracion, Ejecutor, se_puede_codificar
from enrolamiento._nucleo.secreto import Secreto
from enrolamiento._nucleo.utf8 import tiene_surrogates
from enrolamiento._nucleo.validacion import Rechazo
from enrolamiento._version import VERSION as _VERSION
from enrolamiento.transporte import Transporte

__all__ = ["ClienteEnrolamiento"]

_PREFIJO: Final = "ClienteEnrolamiento"
_URL_BASE: Final = "https://api.enrolamiento.cl"
_URL_DEL_SANDBOX: Final = "https://sandbox.enrolamiento.cl"
_NO_SE_COPIA: Final = "El cliente no se puede copiar ni serializar: créelo de nuevo en cada proceso."
_SIN_CONFIGURAR: Final = f"{_PREFIJO}: no se pudo crear el cliente con las opciones recibidas."


class ClienteEnrolamiento(GruposDelCliente):
    """Cliente de la API de Enrolamiento.

    ```python
    from enrolamiento import ClienteEnrolamiento

    cliente = ClienteEnrolamiento(ambiente=0)  # usuario y apikey desde ENROLAMIENTO_USUARIO y ENROLAMIENTO_APIKEY
    caf = cliente.caf.descargar(rut="76123456-7", tipoDocumento=33, cantidad=10)
    ```

    Opciones, todas por nombre:

    - `usuario` y `apikey`: las credenciales. Si faltan, se leen de `ENROLAMIENTO_USUARIO` y `ENROLAMIENTO_APIKEY`
      en el primer pedido (no al crear el cliente).
    - `ambiente`: el `int` 0 (homologación) o 1 (producción), para las operaciones que lo reciben. El de la llamada
      gana. Sin ninguno, esas operaciones no se envían: la API operaría en producción.
    - `url_base`: por omisión, `https://api.enrolamiento.cl`. `URL_DEL_SANDBOX` prueba sin cuenta.
    - `timeout_ms` (65000): tope total de cada intento. `max_reintentos` (2, de 0 a 10) y `espera_maxima_ms` (30000):
      los reintentos de la guía 4.
    - `cabeceras`: cabeceras HTTP que se agregan a cada pedido. Un `User-Agent` va detrás del del SDK.
    - `transporte`: otro cliente HTTP (ver `enrolamiento.transporte.Transporte`); por omisión, urllib.

    Un cliente se comparte entre hilos. No se copia ni se serializa, y su `repr` no muestra las credenciales.
    Lanza `ErrorDeConfiguracion` si una opción no sirve.
    """

    __slots__ = ("_ejecutor",)

    VERSION: ClassVar[str] = _VERSION
    """La versión de este SDK. Va en el `User-Agent` de cada pedido (`enrolamiento-python/<VERSION>`)."""

    VERSION_DEL_CONTRATO: ClassVar[str] = _VERSION_DEL_CONTRATO
    """`info.version` del contrato de la API del que se generó este SDK (guía 11)."""

    URL_DEL_SANDBOX: ClassVar[str] = _URL_DEL_SANDBOX
    """El sandbox público: responde los ejemplos del contrato, sin cuenta y con cualquier credencial. Se pasa como
    `url_base`."""

    _ejecutor: Ejecutor

    def __init__(
        self,
        *,
        usuario: str | None = None,
        apikey: str | None = None,
        ambiente: int | None = None,
        url_base: str | None = None,
        timeout_ms: int = 65000,
        max_reintentos: int = 2,
        espera_maxima_ms: int = 30000,
        cabeceras: Mapping[str, str | None] | None = None,
        transporte: Transporte | None = None,
    ) -> None:
        config = _configurar(
            usuario=usuario,
            apikey=apikey,
            ambiente=ambiente,
            url_base=url_base,
            timeout_ms=timeout_ms,
            max_reintentos=max_reintentos,
            espera_maxima_ms=espera_maxima_ms,
            cabeceras=cabeceras,
            transporte=transporte,
        )
        # Lo recibido no queda en este marco, que va en la traza del error.
        del usuario, apikey, url_base, cabeceras
        if isinstance(config, str):
            raise ErrorDeConfiguracion(config)
        ejecutor = Ejecutor(config)
        GruposDelCliente.__init__(self, ejecutor)
        self._ejecutor = ejecutor

    @classmethod
    def _para_pruebas(
        cls,
        *,
        transporte: Transporte,
        dormir: Callable[[int], None] | None = None,
        azar: Callable[[], float] | None = None,
        usuario: str | None = None,
        apikey: str | None = None,
        ambiente: int | None = None,
        url_base: str | None = None,
        timeout_ms: int = 65000,
        max_reintentos: int = 2,
        espera_maxima_ms: int = 30000,
        cabeceras: Mapping[str, str | None] | None = None,
    ) -> Self:
        """Un cliente con sustitutos para las pruebas del SDK: `transporte` recibe cada intento, `dormir` la espera
        antes de un reintento (en milisegundos) y `azar` da el factor de la espera. No es parte de la API pública."""
        cliente = cls(
            usuario=usuario,
            apikey=apikey,
            ambiente=ambiente,
            url_base=url_base,
            timeout_ms=timeout_ms,
            max_reintentos=max_reintentos,
            espera_maxima_ms=espera_maxima_ms,
            cabeceras=cabeceras,
            transporte=transporte,
        )
        del usuario, apikey, url_base, cabeceras
        ejecutor = Ejecutor(cliente._ejecutor.config, dormir=dormir, azar=azar)
        GruposDelCliente.__init__(cliente, ejecutor)
        cliente._ejecutor = ejecutor
        return cliente

    def __repr__(self) -> str:
        """La configuración sin las credenciales, sin los valores de las cabeceras y sin una `url_base` propia (puede
        nombrar un host interno): la de omisión y la del sandbox sí se muestran."""
        ejecutor: Ejecutor | None = getattr(self, "_ejecutor", None)
        if ejecutor is None:
            return f"{type(self).__name__}(sin configurar)"
        c = ejecutor.config
        nombres = [nombre for nombre, _ in c.cabeceras]
        return (
            f"{type(self).__name__}(ambiente={c.ambiente!r}, url_base={c.url_base_visible!r}, "
            f"timeout_ms={c.timeout_ms}, max_reintentos={c.max_reintentos}, espera_maxima_ms={c.espera_maxima_ms}, "
            f"cabeceras={nombres!r})"
        )

    def __reduce__(self) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __reduce_ex__(self, protocolo: object, /) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __getstate__(self) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __copy__(self) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)

    def __deepcopy__(self, memo: object, /) -> NoReturn:
        raise ErrorDeConfiguracion(_NO_SE_COPIA)


def _configurar(
    *,
    usuario: object,
    apikey: object,
    ambiente: object,
    url_base: object,
    timeout_ms: object,
    max_reintentos: object,
    espera_maxima_ms: object,
    cabeceras: object,
    transporte: object,
) -> Configuracion | str:
    """Las opciones validadas, o el mensaje del `ErrorDeConfiguracion`. Nunca lanza: el error se lanza desde el
    constructor, sin este marco (que tiene los valores) en su traza."""
    mensaje: str | None = None
    try:
        return _validar(
            usuario=usuario,
            apikey=apikey,
            ambiente=ambiente,
            url_base=url_base,
            timeout_ms=timeout_ms,
            max_reintentos=max_reintentos,
            espera_maxima_ms=espera_maxima_ms,
            cabeceras=cabeceras,
            transporte=transporte,
        )
    except Rechazo as rechazo:
        mensaje = rechazo.mensaje
    except Exception:  # noqa: BLE001 — lo ajeno no se copia (guía 6)
        mensaje = _SIN_CONFIGURAR
    return mensaje


def _validar(
    *,
    usuario: object,
    apikey: object,
    ambiente: object,
    url_base: object,
    timeout_ms: object,
    max_reintentos: object,
    espera_maxima_ms: object,
    cabeceras: object,
    transporte: object,
) -> Configuracion:
    credenciales: list[Secreto | None] = []
    for nombre, valor in (("usuario", usuario), ("apikey", apikey)):
        if valor is not None and not isinstance(valor, str):
            raise Rechazo(f"{_PREFIJO}: `{nombre}` debe ser un texto; se recibió {validacion.describir(valor)}.")
        if valor is not None and (tiene_surrogates(valor) or not se_puede_codificar(valor)):
            raise Rechazo(
                f"{_PREFIJO}: `{nombre}` trae un carácter que no se puede codificar en UTF-8 (un surrogate suelto)."
            )
        credenciales.append(None if valor is None else Secreto(valor))
    url = validacion.url_base(_PREFIJO, _URL_BASE if url_base is None else url_base)
    if transporte is not None and not callable(getattr(transporte, "enviar", None)):
        raise Rechazo(
            f"{_PREFIJO}: `transporte` debe tener un método `enviar` (ver enrolamiento.transporte.Transporte); se "
            f"recibió {validacion.describir(transporte)}."
        )
    return Configuracion(
        usuario=credenciales[0],
        apikey=credenciales[1],
        ambiente=None if ambiente is None else validacion.ambiente(_PREFIJO, ambiente),
        url_base=Secreto(url),
        url_base_visible=url if url in (_URL_BASE, _URL_DEL_SANDBOX) else "[otra]",
        timeout_ms=validacion.entero(_PREFIJO, "timeout_ms", timeout_ms, 1, validacion.MILISEGUNDOS_MAXIMOS),
        max_reintentos=validacion.entero(_PREFIJO, "max_reintentos", max_reintentos, 0, validacion.REINTENTOS_MAXIMOS),
        espera_maxima_ms=validacion.entero(
            _PREFIJO, "espera_maxima_ms", espera_maxima_ms, 0, validacion.MILISEGUNDOS_MAXIMOS
        ),
        cabeceras=tuple(
            (nombre, Secreto(valor))
            for nombre, valor in ([] if cabeceras is None else validacion.cabeceras(_PREFIJO, cabeceras))
        ),
        transporte=transporte,  # type: ignore[arg-type]
    )
