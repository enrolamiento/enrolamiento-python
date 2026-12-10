"""Ningún secreto queda a la vista (decisión 6 del spec, Review Focus 1): ni la `apikey`, ni la `Contrasenna`, ni el
PFX (`Data`), ni el valor de un parámetro de texto, ni la cabecera `Authorization`.

Se buscan en `repr`, `str` y `vars` del cliente; en todo lo alcanzable desde el cliente con `gc.get_referents`
(deteniéndose en tipos, funciones, módulos, marcos y trazas: el valor de un `Secreto` vive en un global de su módulo,
lo que no se promete); en los errores (`str`, `repr`, `args`, `vars`, sin `__cause__` ni `__context__`); y en las
variables locales de los marcos del SDK de la traza de cada error. Los marcos de urllib no se prometen.
"""

# pyright: reportPrivateUsage=false
# (las pruebas crean el cliente con `_para_pruebas`)

from __future__ import annotations

import base64
import gc
import types
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from typing import Any

import pytest

import enrolamiento
from enrolamiento import ClienteEnrolamiento, EnrolamientoError
from enrolamiento.transporte import FallaDeRed, Respuesta

APIKEY = "apikey-sembrada-7f3c"
CONTRASENNA = "contrasenna-sembrada-91"
DATA = "pfx-sembrado-b64x"
RUT = "rut-sembrado-55"
MENSAJE = "mensaje-sembrado-q"
AUTORIZACION = base64.b64encode(f"usuario-x:{APIKEY}".encode()).decode()
SEMBRADOS = (APIKEY, CONTRASENNA, DATA, RUT, MENSAJE, AUTORIZACION)
PAQUETE = str(Path(enrolamiento.__file__).resolve().parent)

_DETENERSE_EN = (
    type,
    types.FunctionType,
    types.BuiltinFunctionType,
    types.ModuleType,
    types.FrameType,
    types.TracebackType,
    types.CodeType,
)


class Transporte:
    """No anota nada (un transporte que guarda los pedidos los tendría): responde o lanza lo que se le ponga."""

    def __init__(self, respuesta: Respuesta | BaseException | type[BaseException]) -> None:
        self.respuesta = respuesta

    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        if isinstance(self.respuesta, type):
            raise self.respuesta(metodo, url, cabeceras, cuerpo)
        if isinstance(self.respuesta, BaseException):
            raise self.respuesta
        return self.respuesta


class Ajena(RuntimeError):
    """Lo que lanzaría un transporte descuidado: la URL, las cabeceras y el cuerpo en el mensaje y en `args`."""


def _textos(raiz: object) -> Iterator[str]:
    """Todo texto alcanzable desde `raiz` (también los bytes, leídos como latin-1)."""
    vistos: set[int] = set()
    pendientes: list[object] = [raiz]
    while pendientes:
        actual = pendientes.pop()
        if id(actual) in vistos:
            continue
        vistos.add(id(actual))
        if isinstance(actual, str):
            yield actual
            continue
        if isinstance(actual, (bytes, bytearray)):
            yield bytes(actual).decode("latin-1")
            continue
        if isinstance(actual, _DETENERSE_EN) and actual is not raiz:
            continue
        pendientes.extend(gc.get_referents(actual))


def _sin_sembrados(donde: str, raiz: object) -> None:
    for texto in _textos(raiz):
        for sembrado in SEMBRADOS:
            assert sembrado not in texto, f"{donde}: aparece un valor sembrado"


def _cliente(respuesta: Respuesta | BaseException | type[BaseException]) -> ClienteEnrolamiento:
    return ClienteEnrolamiento._para_pruebas(
        transporte=Transporte(respuesta),
        dormir=lambda _ms: None,
        azar=lambda: 0.5,
        usuario="usuario-x",
        apikey=APIKEY,
        ambiente=0,
        cabeceras={"X-Traza": "t"},
    )


def _anular(c: ClienteEnrolamiento, **extra: Any) -> object:  # noqa: ANN401
    params: dict[str, Any] = {
        "rut": RUT,
        "tipoDocumento": 33,
        "folioInicial": 1,
        "folioFinal": 2,
        "mensaje": MENSAJE,
        "Contrasenna": CONTRASENNA,
        "Data": DATA,
    }
    return c.caf.anulacion_masiva_anular(**(params | extra))


def _revisar_error(donde: str, error: EnrolamientoError) -> None:
    assert error.__cause__ is None, donde
    assert error.__context__ is None, donde
    for texto in (str(error), repr(error), repr(error.args), repr(vars(error))):
        for sembrado in SEMBRADOS:
            assert sembrado not in texto, f"{donde}: el error muestra un valor sembrado"
    _sin_sembrados(f"{donde}, el error", error)
    marcos = 0
    tb = error.__traceback__
    while tb is not None:
        marco = tb.tb_frame
        if str(Path(marco.f_code.co_filename).resolve()).startswith(PAQUETE):
            marcos += 1
            for nombre, valor in marco.f_locals.items():
                _sin_sembrados(f"{donde}, {marco.f_code.co_name}:{nombre}", valor)
        tb = tb.tb_next
    assert marcos > 0, f"{donde}: la traza no pasa por el SDK"


ESCENARIOS: dict[
    str, tuple[Respuesta | BaseException | type[BaseException], Callable[[ClienteEnrolamiento], object]]
] = {
    "clave desconocida": (Respuesta(status=200, cabeceras={}, cuerpo=b"{}"), lambda c: _anular(c, Mensaje=MENSAJE)),
    "ambiente inválido": (Respuesta(status=200, cabeceras={}, cuerpo=b"{}"), lambda c: _anular(c, ambiente="1")),
    "opción inválida": (
        Respuesta(status=200, cabeceras={}, cuerpo=b"{}"),
        lambda c: _anular(c, opciones={"max_reintentos": 99}),
    ),
    "cuerpo con surrogate": (
        Respuesta(status=200, cabeceras={}, cuerpo=b"{}"),
        lambda c: _anular(c, Data=DATA + "\ud800"),
    ),
    "error de la API": (Respuesta(status=500, cabeceras={"x-codigo-error": "UKN"}, cuerpo=b"UKN:fallo"), _anular),
    "2xx no JSON": (Respuesta(status=200, cabeceras={}, cuerpo=b"<html>"), _anular),
    "falla de red": (FallaDeRed(tiempo_agotado=False, pudo_enviarse=True), _anular),
    "tope vencido": (FallaDeRed(tiempo_agotado=True, pudo_enviarse=True), _anular),
    "excepción ajena con los secretos": (Ajena, _anular),
}


@pytest.mark.parametrize("nombre", list(ESCENARIOS))
def test_un_error_no_muestra_secretos(nombre: str) -> None:
    respuesta, llamar = ESCENARIOS[nombre]
    c = _cliente(respuesta)
    error: EnrolamientoError | None = None
    try:
        llamar(c)
    except EnrolamientoError as e:
        error = e
    assert error is not None
    _revisar_error(nombre, error)
    _sin_sembrados(f"{nombre}, el cliente después", c)


def test_el_cliente_no_muestra_secretos_antes_ni_despues_de_un_pedido() -> None:
    c = _cliente(Respuesta(status=200, cabeceras={}, cuerpo=b'{"ok":1}'))
    for momento in ("antes", "después"):
        assert APIKEY not in repr(c)
        assert APIKEY not in str(c)
        with pytest.raises(TypeError):
            vars(c)
        _sin_sembrados(f"el cliente, {momento}", c)
        _sin_sembrados(f"un grupo, {momento}", c.caf)
        _anular(c)


def test_crear_un_cliente_con_una_opcion_invalida_no_muestra_la_apikey() -> None:
    error: EnrolamientoError | None = None
    try:
        ClienteEnrolamiento(usuario="usuario-x", apikey=APIKEY, url_base=f"https://x/{RUT}?{MENSAJE}")
    except EnrolamientoError as e:
        error = e
    assert error is not None
    _revisar_error("constructor", error)


def test_el_recorrido_encuentra_lo_que_no_esta_oculto() -> None:
    """La prueba prueba algo: un objeto con la apikey a la vista se encuentra."""

    class Visible:
        def __init__(self) -> None:
            self.datos = {"clave": [APIKEY]}

    with pytest.raises(AssertionError):
        _sin_sembrados("visible", Visible())
