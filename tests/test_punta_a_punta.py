"""El cliente de punta a punta contra un servidor HTTP local, con el transporte por omisión (`TransporteUrllib`) y con
la receta de `requests`: lo que llega al servidor es lo que la guía pide, byte a byte."""

from __future__ import annotations

import http.server
import importlib
import json
import sys
import threading
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import pytest

import enrolamiento
from enrolamiento import ClienteEnrolamiento, ErrorDeNegocio
from enrolamiento._nucleo import ejecutor as modulo_ejecutor
from enrolamiento._nucleo.transporte_urllib import TransporteUrllib
from enrolamiento.transporte import Transporte


@dataclass
class Recibido:
    metodo: str
    ruta: str
    cabeceras_crudas: list[tuple[bytes, bytes]]
    cuerpo: bytes

    def cabecera(self, nombre: str) -> bytes:
        valores = [v for n, v in self.cabeceras_crudas if n.lower() == nombre.lower().encode()]
        assert len(valores) == 1, nombre
        return valores[0]


class _Servidor(http.server.ThreadingHTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Atencion)
        self.recibidos: list[Recibido] = []
        self.respuestas: list[tuple[int, dict[str, str], bytes]] = []


class _Atencion(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Servidor  # type: ignore[mutable-override]  # el servidor de este archivo

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 — la firma de http.server
        pass

    def _atender(self) -> None:
        largo = int(self.headers.get("Content-Length") or "0")
        cuerpo = self.rfile.read(largo)
        # Las cabeceras como bytes: `http.client` las lee como latin-1, así que se vuelven a codificar igual.
        crudas = [(n.encode("latin-1"), v.encode("latin-1")) for n, v in self.headers.raw_items()]
        self.server.recibidos.append(Recibido(self.command, self.path, crudas, cuerpo))
        status, cabeceras, respuesta = self.server.respuestas.pop(0)
        self.send_response(status)
        for nombre, valor in cabeceras.items():
            self.send_header(nombre, valor)
        self.send_header("Content-Length", str(len(respuesta)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(respuesta)

    do_GET = do_POST = _atender


@pytest.fixture
def servidor() -> Iterator[_Servidor]:
    s = _Servidor()
    hilo = threading.Thread(target=s.serve_forever, daemon=True)
    hilo.start()
    try:
        yield s
    finally:
        s.shutdown()
        s.server_close()
        hilo.join()


def _url(s: _Servidor) -> str:
    return f"http://127.0.0.1:{s.server_address[1]}"


def _transporte_requests() -> Transporte:
    pytest.importorskip("requests", reason="la receta de requests necesita requests (dependencia de prueba)")
    sys.path.insert(0, str(Path(__file__).parent / "recetas"))
    try:
        receta = importlib.import_module("transporte_requests")
    finally:
        sys.path.pop(0)
    return cast("Transporte", receta.TransporteRequests())


def test_caf_descargar_con_el_transporte_por_omision(servidor: _Servidor, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENROLAMIENTO_USUARIO", "usuario-local")
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "apikey-local")
    creados: list[TransporteUrllib] = []

    def crear() -> TransporteUrllib:
        creados.append(TransporteUrllib())
        return creados[-1]

    monkeypatch.setattr(modulo_ejecutor, "TransporteUrllib", crear)
    servidor.respuestas = [(200, {"Content-Type": "application/json"}, '\ufeff{"Folios": "ñ"}'.encode())]
    cliente = ClienteEnrolamiento(ambiente=0, url_base=_url(servidor), cabeceras={"User-Agent": "mi-erp/2.3"})

    datos: object = cliente.caf.descargar(
        rut="11111111-1", tipoDocumento=33, cantidad=10, Data="cGZ4", Contrasenna="clave ñ", descargarCafAntiguos=True
    )

    assert datos == {"Folios": "ñ"}
    assert len(creados) == 1
    [r] = servidor.recibidos
    assert r.metodo == "POST"
    assert r.ruta == "/v1/caf/11111111-1/descargar/33/10?descargarCafAntiguos=true&ambiente=0"
    assert json.loads(r.cuerpo) == {"Data": "cGZ4", "Contrasenna": "clave ñ"}
    assert r.cuerpo == '{"Data":"cGZ4","Contrasenna":"clave ñ"}'.encode()
    assert r.cabecera("Authorization") == b"Basic dXN1YXJpby1sb2NhbDphcGlrZXktbG9jYWw="
    assert r.cabecera("User-Agent") == f"enrolamiento-python/{enrolamiento.VERSION} mi-erp/2.3".encode()
    assert r.cabecera("Content-Type") == b"application/json"
    assert r.cabecera("Accept") == b"application/json"


def test_un_error_de_la_api_llega_clasificado(servidor: _Servidor) -> None:
    servidor.respuestas = [(409, {"X-Codigo-Error": "CAF_ERROR", "X-Reintentable": "no"}, b"CAF_ERROR:SUB:no hay")]
    cliente = ClienteEnrolamiento(usuario="u", apikey="k", ambiente=0, url_base=_url(servidor))
    with pytest.raises(ErrorDeNegocio) as capturado:
        cliente.caf.listar(rut="11111111-1", tipoDocumento=33)
    error = capturado.value
    assert (error.status, error.codigo, error.subcodigo, error.mensaje) == (409, "CAF_ERROR", "SUB", "no hay")
    assert error.cabeceras["x-reintentable"] == "no"
    assert error.__cause__ is None
    assert error.__context__ is None
    assert len(servidor.recibidos) == 1


@pytest.mark.parametrize("transporte", ["urllib", "requests"])
def test_una_cabecera_en_latin1_llega_como_un_byte(servidor: _Servidor, transporte: str) -> None:
    """Guía 11: un carácter entre U+0080 y U+00FF de un valor de cabecera sale como su byte en Latin-1 (`ñ` es 0xF1),
    en las `cabeceras` y en un parámetro que va en una cabecera."""
    elegido = TransporteUrllib() if transporte == "urllib" else _transporte_requests()
    servidor.respuestas = [(200, {}, b"{}")]
    cliente = ClienteEnrolamiento(
        usuario="u",
        apikey="k",
        ambiente=0,
        url_base=_url(servidor),
        cabeceras={"X-Sucursal": "Ñuñoa"},
        transporte=elegido,
    )
    opciones: Any = {"cabeceras": {"User-Agent": "año/1"}}
    cliente.caf.descargar(rut="1-9", tipoDocumento=33, cantidad=1, consultar_sii="señal", opciones=opciones)
    [r] = servidor.recibidos
    assert r.cabecera("X-Sucursal") == b"\xd1u\xf1oa"
    assert r.cabecera("X-Consultar-Sii") == b"se\xf1al"
    assert r.cabecera("User-Agent") == f"enrolamiento-python/{enrolamiento.VERSION} a\xf1o/1".encode("latin-1")
