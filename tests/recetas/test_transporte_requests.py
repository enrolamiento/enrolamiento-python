"""La receta de `requests` (docs/recetas.md) cumple `Transporte` contra un servidor local.

`requests` es una dependencia de prueba: sin ella, la prueba se salta.
"""

from __future__ import annotations

import http.server
import json
import socket
import threading
import time
from collections.abc import Iterator

import pytest

from enrolamiento.transporte import FallaDeRed, Respuesta, Transporte

pytest.importorskip("requests", reason="la receta de requests necesita requests (dependencia de prueba)")

from transporte_requests import TransporteRequests

SECRETO = "Basic cmVjZXRhLWRlLXBydWViYQ=="
_ALTO = threading.Event()
_PEDIDOS: list[str] = []


class _Atencion(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - la firma de http.server
        pass

    def _responder(self, status: int, cuerpo: bytes, cabeceras: tuple[tuple[str, str], ...] = ()) -> None:
        self.send_response(status)
        for nombre, valor in cabeceras:
            self.send_header(nombre, valor)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_POST(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        largo = int(self.headers.get("Content-Length", "0"))
        cuerpo = self.rfile.read(largo) if largo else b""
        _PEDIDOS.append(self.path)
        if self.path == "/eco":
            eco = {"metodo": self.command, "authorization": self.headers["Authorization"], "cuerpo": cuerpo.decode()}
            self._responder(200, json.dumps(eco).encode(), (("X-Repetida", "uno"), ("X-Repetida", "dos")))
        elif self.path == "/error":
            self._responder(500, b"CODIGO: algo fallo")
        elif self.path == "/redirige":
            self._responder(302, b"se mueve", (("Location", "/eco"),))
        elif self.path == "/gotea":
            self.send_response(200)
            self.send_header("Content-Length", "400")
            self.end_headers()
            for _ in range(400):
                if _ALTO.wait(0.05):
                    return
                self.wfile.write(b"x")
                self.wfile.flush()


@pytest.fixture
def url() -> Iterator[str]:
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Atencion)
    servidor.daemon_threads = True
    _ALTO.clear()
    _PEDIDOS.clear()
    threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_address[1]}"
    _ALTO.set()
    servidor.shutdown()
    servidor.server_close()


@pytest.fixture(autouse=True)
def sin_proxies(monkeypatch: pytest.MonkeyPatch) -> None:
    for nombre in ("http_proxy", "https_proxy", "no_proxy", "all_proxy"):
        monkeypatch.delenv(nombre, raising=False)
        monkeypatch.delenv(nombre.upper(), raising=False)


def _enviar(transporte: Transporte, url: str, *, metodo: str = "GET", timeout_s: float = 5.0) -> Respuesta:
    return transporte.enviar(
        metodo=metodo, url=url, cabeceras=[("Authorization", SECRETO)], cuerpo=b"{}", timeout_s=timeout_s
    )


def _falla(transporte: Transporte, url: str, *, timeout_s: float = 5.0) -> FallaDeRed:
    with pytest.raises(FallaDeRed) as info:
        _enviar(transporte, url, timeout_s=timeout_s)
    assert info.value.__cause__ is None
    assert info.value.__context__ is None
    return info.value


def test_200_con_cabeceras_en_minusculas(url: str) -> None:
    respuesta = _enviar(TransporteRequests(), f"{url}/eco", metodo="POST")
    assert respuesta.status == 200
    assert json.loads(respuesta.cuerpo) == {"metodo": "POST", "authorization": SECRETO, "cuerpo": "{}"}
    assert respuesta.cabeceras["x-repetida"] == "uno, dos"


def test_un_500_vuelve_con_su_cuerpo(url: str) -> None:
    respuesta = _enviar(TransporteRequests(), f"{url}/error")
    assert (respuesta.status, respuesta.cuerpo) == (500, b"CODIGO: algo fallo")


def test_un_3xx_no_se_sigue(url: str) -> None:
    respuesta = _enviar(TransporteRequests(), f"{url}/redirige")
    assert respuesta.status == 302
    assert respuesta.cabeceras["location"] == "/eco"
    assert respuesta.cuerpo == b"se mueve"
    assert _PEDIDOS == ["/redirige"]


def test_un_servidor_que_gotea_no_estira_el_tope(url: str) -> None:
    inicio = time.monotonic()
    falla = _falla(TransporteRequests(), f"{url}/gotea", timeout_s=0.5)
    assert falla.tiempo_agotado
    assert falla.pudo_enviarse
    assert time.monotonic() - inicio < 2.0


def test_conexion_rechazada_no_se_envio() -> None:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        puerto = sock.getsockname()[1]
    falla = _falla(TransporteRequests(), f"http://127.0.0.1:{puerto}/eco")
    assert not falla.pudo_enviarse
    assert not falla.tiempo_agotado
