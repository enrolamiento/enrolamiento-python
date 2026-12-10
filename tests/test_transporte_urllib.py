"""`_nucleo/transporte_urllib.py` contra servidores locales (`http.server` en hilos, puerto 0).

Cubre lo de la decisión 5 del diseño: sin redirecciones, proxies del entorno, tope total por intento, cuerpo de los
status que no son 2xx, fallas convertidas y lanzadas fuera del `except`, TLS verificado y hilos.
"""

from __future__ import annotations

import http.server
import json
import selectors
import shutil
import socket
import ssl
import subprocess
import threading
import time
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from types import TracebackType
from typing import ClassVar
from urllib.parse import parse_qs, urlsplit

import pytest

from enrolamiento._nucleo import transporte_urllib as modulo_del_transporte
from enrolamiento._nucleo.transporte_urllib import FallaDeCertificado, TransporteUrllib
from enrolamiento.transporte import FallaDeRed, Respuesta, Transporte

SECRETO = "Basic c2VjcmV0by1kZS1wcnVlYmEtOWQ0Mg=="
TEXTO_DEL_PARAMETRO = "parametro-sembrado-5b1e"
_VARIABLES_DE_PROXY = ("http_proxy", "https_proxy", "no_proxy", "all_proxy", "REQUEST_METHOD")


# --- Servidores --------------------------------------------------------------------------------------------------


@dataclass
class _Registro:
    pedidos: list[tuple[str, str, dict[str, str]]] = field(default_factory=list[tuple[str, str, dict[str, str]]])
    candado: threading.Lock = field(default_factory=threading.Lock)
    alto: threading.Event = field(default_factory=threading.Event)

    def anotar(self, metodo: str, ruta: str, cabeceras: dict[str, str]) -> None:
        with self.candado:
            self.pedidos.append((metodo, ruta, cabeceras))


class _Servidor(http.server.ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, atencion: type[http.server.BaseHTTPRequestHandler], contexto: ssl.SSLContext | None) -> None:
        super().__init__(("127.0.0.1", 0), atencion)
        self.registro = _Registro()
        self.contexto = contexto

    def get_request(self) -> tuple[socket.socket, tuple[str, int]]:
        sock, direccion = super().get_request()
        sock.settimeout(5)
        if self.contexto is not None:
            sock = self.contexto.wrap_socket(sock, server_side=True, do_handshake_on_connect=False)
        return sock, direccion

    def handle_error(self, request: object, client_address: object) -> None:
        """Sin trazas en la salida: las fallas de TLS y las desconexiones son a propósito."""


class _Atencion(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    @property
    def registro(self) -> _Registro:
        assert isinstance(self.server, _Servidor)
        return self.server.registro

    def setup(self) -> None:
        if isinstance(self.request, ssl.SSLSocket):
            self.request.do_handshake()
        super().setup()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 - la firma de http.server
        pass

    def do_GET(self) -> None:
        self._atender()

    def do_POST(self) -> None:
        self._atender()

    def do_DELETE(self) -> None:
        self._atender()

    def _responder(self, status: int, cuerpo: bytes, cabeceras: list[tuple[str, str]] | None = None) -> None:
        self.send_response(status)
        for nombre, valor in cabeceras or []:
            self.send_header(nombre, valor)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _gotear(self, datos: bytes) -> None:
        for i in range(len(datos)):
            if self.registro.alto.wait(0.05):
                return
            self.wfile.write(datos[i : i + 1])
            self.wfile.flush()

    def _atender(self) -> None:
        largo = int(self.headers.get("Content-Length", "0"))
        cuerpo = self.rfile.read(largo) if largo else b""
        recibidas = {k.lower(): v for k, v in self.headers.items()}
        self.registro.anotar(self.command, self.path, recibidas)
        partes = urlsplit(self.path)
        ruta = partes.path
        if ruta == "/eco":
            eco = {"metodo": self.command, "ruta": self.path, "cabeceras": recibidas, "cuerpo": cuerpo.decode()}
            self._responder(200, json.dumps(eco).encode(), [("Content-Type", "application/json")])
        elif ruta == "/repetida":
            self._responder(200, b"{}", [("X-Repetida", "uno"), ("X-Repetida", "dos"), ("X-Mayus", "Valor ")])
        elif ruta == "/error404":
            self._responder(404, b'{"Message":"no existe"}')
        elif ruta == "/error500":
            self._responder(500, b"CODIGO: algo fallo")
        elif ruta == "/redirige":
            destino = parse_qs(partes.query)["a"][0]
            self._responder(302, b"se mueve", [("Location", destino)])
        elif ruta == "/grande":
            self._responder(200, bytes(range(256)) * 4096)
        elif ruta == "/gotea":
            self.send_response(200)
            self.send_header("Content-Length", "400")
            self.end_headers()
            self.wfile.flush()
            self._gotear(b"x" * 400)
        elif ruta == "/gotea-cabeceras":
            self._gotear(b"HTTP/1.1 200 OK\r\nX-Lenta: " + b"y" * 400)
        elif ruta == "/mudo":
            self.registro.alto.wait(10)
        elif ruta == "/corta":
            self.send_response(200)
            self.send_header("Content-Length", "100")
            self.end_headers()
            self.wfile.write(b"z" * 10)
            self.wfile.flush()
            self.close_connection = True
        else:
            self._responder(418, b"")


class _Proxy(_Atencion):
    """Un proxy HTTP de prueba: anota el pedido absoluto o el `CONNECT`, y hace de túnel si `rechazar` es falso."""

    rechazar: ClassVar[bool] = False

    def do_GET(self) -> None:
        self.registro.anotar("GET", self.path, {k.lower(): v for k, v in self.headers.items()})
        cuerpo = b"desde-proxy"
        self.send_response(200)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_CONNECT(self) -> None:
        self.registro.anotar("CONNECT", self.path, {k.lower(): v for k, v in self.headers.items()})
        if type(self).rechazar:
            self.send_response(403)
            self.send_header("Content-Length", "0")
            self.end_headers()
            self.close_connection = True
            return
        host, _, puerto = self.path.rpartition(":")
        destino = socket.create_connection((host, int(puerto)), timeout=5)
        self.send_response(200, "Connection established")
        self.end_headers()
        self.wfile.flush()
        cliente: socket.socket = self.connection
        with selectors.DefaultSelector() as selector, destino:
            selector.register(cliente, selectors.EVENT_READ, destino)
            selector.register(destino, selectors.EVENT_READ, cliente)
            while not self.registro.alto.is_set():
                for clave, _ in selector.select(timeout=0.2):
                    origen = clave.fileobj
                    assert isinstance(origen, socket.socket)
                    datos = origen.recv(65536)
                    if not datos:
                        return
                    otro = clave.data
                    assert isinstance(otro, socket.socket)
                    otro.sendall(datos)
        self.close_connection = True


class _Rechazador(_Proxy):
    rechazar = True


@dataclass
class Local:
    url: str
    registro: _Registro
    puerto: int


def _arrancar(
    atencion: type[http.server.BaseHTTPRequestHandler], contexto: ssl.SSLContext | None = None
) -> tuple[_Servidor, Local]:
    servidor = _Servidor(atencion, contexto)
    threading.Thread(target=servidor.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    puerto = servidor.server_address[1]
    esquema = "https" if contexto is not None else "http"
    return servidor, Local(url=f"{esquema}://127.0.0.1:{puerto}", registro=servidor.registro, puerto=puerto)


def _detener(servidor: _Servidor) -> None:
    servidor.registro.alto.set()
    servidor.shutdown()
    servidor.server_close()


@pytest.fixture
def local() -> Iterator[Local]:
    servidor, datos = _arrancar(_Atencion)
    yield datos
    _detener(servidor)


@pytest.fixture
def otro() -> Iterator[Local]:
    servidor, datos = _arrancar(_Atencion)
    yield datos
    _detener(servidor)


@pytest.fixture
def proxy() -> Iterator[Local]:
    servidor, datos = _arrancar(_Proxy)
    yield datos
    _detener(servidor)


@pytest.fixture(autouse=True)
def sin_proxies(monkeypatch: pytest.MonkeyPatch) -> None:
    """Las pruebas no heredan los proxies de quien las corre: urllib lee las dos grafías."""
    for nombre in _VARIABLES_DE_PROXY:
        monkeypatch.delenv(nombre, raising=False)
        monkeypatch.delenv(nombre.upper(), raising=False)


@dataclass
class Certificados:
    ca: Path
    certificado: Path
    clave: Path


@pytest.fixture(scope="module")
def certificados(tmp_path_factory: pytest.TempPathFactory) -> Certificados:
    """Una CA y un certificado para 127.0.0.1, generados con `openssl` (no hay `cryptography` entre las
    dependencias de desarrollo)."""
    openssl = shutil.which("openssl")
    if openssl is None:
        pytest.skip("Sin el ejecutable openssl no se puede generar el certificado autofirmado de la prueba.")
    carpeta = tmp_path_factory.mktemp("tls")
    ca, ca_clave = carpeta / "ca.pem", carpeta / "ca.key"
    certificado, clave, pedido = carpeta / "srv.pem", carpeta / "srv.key", carpeta / "srv.csr"
    extensiones = carpeta / "ext.cnf"
    extensiones.write_text(
        "subjectAltName=IP:127.0.0.1,DNS:localhost\n"
        "basicConstraints=critical,CA:FALSE\n"
        "keyUsage=critical,digitalSignature\n"
        "extendedKeyUsage=serverAuth\n"
        "subjectKeyIdentifier=hash\n"
        "authorityKeyIdentifier=keyid\n",
        encoding="ascii",
    )
    curva = ["-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes"]
    comandos = [
        [openssl, "req", "-x509", *curva, "-keyout", ca_clave, "-out", ca, "-days", "2", "-subj", "/CN=CA de prueba",
         "-addext", "basicConstraints=critical,CA:TRUE", "-addext", "keyUsage=critical,keyCertSign,cRLSign"],
        [openssl, "req", *curva, "-keyout", clave, "-out", pedido, "-subj", "/CN=127.0.0.1"],
        [openssl, "x509", "-req", "-in", pedido, "-CA", ca, "-CAkey", ca_clave, "-CAcreateserial", "-out",
         certificado, "-days", "2", "-extfile", extensiones],
    ]  # fmt: skip
    for comando in comandos:
        subprocess.run([str(parte) for parte in comando], check=True, capture_output=True, timeout=60)
    return Certificados(ca=ca, certificado=certificado, clave=clave)


@pytest.fixture
def local_tls(certificados: Certificados) -> Iterator[Local]:
    contexto = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
    contexto.load_cert_chain(certificados.certificado, certificados.clave)
    servidor, datos = _arrancar(_Atencion, contexto)
    yield datos
    _detener(servidor)


def _confia_en(certificados: Certificados) -> ssl.SSLContext:
    return ssl.create_default_context(cafile=str(certificados.ca))


# --- Ayudas ------------------------------------------------------------------------------------------------------


def _enviar(
    transporte: Transporte,
    url: str,
    *,
    metodo: str = "GET",
    cabeceras: list[tuple[str, str]] | None = None,
    cuerpo: bytes | None = None,
    timeout_s: float = 5.0,
) -> Respuesta:
    return transporte.enviar(
        metodo=metodo,
        url=url,
        cabeceras=[("Authorization", SECRETO)] if cabeceras is None else cabeceras,
        cuerpo=cuerpo,
        timeout_s=timeout_s,
    )


def _falla(transporte: Transporte, url: str, *, timeout_s: float = 5.0) -> FallaDeRed:
    with pytest.raises(FallaDeRed) as info:
        _enviar(transporte, url, timeout_s=timeout_s)
    falla = info.value
    _sin_rastro(falla)
    return falla


def _sin_rastro(falla: FallaDeRed) -> None:
    """Sin excepción encadenada, y sin la credencial ni la URL en los marcos del transporte que lleva la traza."""
    assert falla.__cause__ is None
    assert falla.__context__ is None
    assert not falla.__suppress_context__
    assert str(falla) == "falla de red"
    traza: TracebackType | None = falla.__traceback__
    marcos_del_transporte = 0
    while traza is not None:
        marco = traza.tb_frame
        if marco.f_code.co_filename == modulo_del_transporte.__file__:
            marcos_del_transporte += 1
            for valor in marco.f_locals.values():
                assert SECRETO not in repr(valor)
                assert TEXTO_DEL_PARAMETRO not in repr(valor)
        traza = traza.tb_next
    assert marcos_del_transporte == 1  # solo `enviar`: los marcos de urllib se soltaron con la excepción original


def _puerto_cerrado() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        puerto: int = sock.getsockname()[1]
    return puerto


# --- Respuestas --------------------------------------------------------------------------------------------------


def test_cumple_el_protocolo() -> None:
    transporte: Transporte = TransporteUrllib()
    assert callable(transporte.enviar)


def test_200_con_metodo_ruta_cabeceras_y_cuerpo_exactos(local: Local) -> None:
    cuerpo = json.dumps({"Contrasenna": "clave ñandú"}, ensure_ascii=False).encode()
    respuesta = _enviar(
        TransporteUrllib(),
        f"{local.url}/eco?ambiente=0",
        metodo="POST",
        cabeceras=[("Authorization", SECRETO), ("Content-Type", "application/json"), ("User-Agent", "sdk/1")],
        cuerpo=cuerpo,
    )
    assert respuesta.status == 200
    assert respuesta.cabeceras["content-type"] == "application/json"
    eco = json.loads(respuesta.cuerpo)
    assert eco["metodo"] == "POST"
    assert eco["ruta"] == "/eco?ambiente=0"
    assert eco["cuerpo"] == '{"Contrasenna": "clave ñandú"}'
    assert eco["cabeceras"]["authorization"] == SECRETO
    assert eco["cabeceras"]["content-type"] == "application/json"
    assert eco["cabeceras"]["user-agent"] == "sdk/1"


def test_sin_cuerpo_no_agrega_content_type_ni_user_agent_de_urllib(local: Local) -> None:
    respuesta = _enviar(TransporteUrllib(), f"{local.url}/eco", metodo="DELETE")
    eco = json.loads(respuesta.cuerpo)
    assert eco["metodo"] == "DELETE"
    assert eco["cuerpo"] == ""
    assert "content-type" not in eco["cabeceras"]
    assert "user-agent" not in eco["cabeceras"]


def test_cabeceras_de_respuesta_en_minusculas_y_las_repetidas_unidas(local: Local) -> None:
    respuesta = _enviar(TransporteUrllib(), f"{local.url}/repetida")
    assert respuesta.cabeceras["x-repetida"] == "uno, dos"
    assert respuesta.cabeceras["x-mayus"] == "Valor"
    assert all(nombre == nombre.lower() for nombre in respuesta.cabeceras)


def test_cabeceras_de_pedido_repetidas_se_unen(local: Local) -> None:
    respuesta = _enviar(TransporteUrllib(), f"{local.url}/eco", cabeceras=[("X-Uno", "a"), ("x-uno", "b")])
    assert json.loads(respuesta.cuerpo)["cabeceras"]["x-uno"] == "a, b"


@pytest.mark.parametrize(("ruta", "status", "cuerpo"), [("/error404", 404, b'{"Message":"no existe"}'),
                                                        ("/error500", 500, b"CODIGO: algo fallo")])  # fmt: skip
def test_un_status_que_no_es_2xx_vuelve_con_su_cuerpo(local: Local, ruta: str, status: int, cuerpo: bytes) -> None:
    respuesta = _enviar(TransporteUrllib(), local.url + ruta)
    assert respuesta.status == status
    assert respuesta.cuerpo == cuerpo


def test_si_urllib_lanzara_http_error_su_cuerpo_se_lee(local: Local) -> None:
    transporte = TransporteUrllib()
    abridor = transporte._abridor  # pyright: ignore[reportPrivateUsage]
    abridor.add_handler(urllib.request.HTTPErrorProcessor())
    abridor.add_handler(urllib.request.HTTPDefaultErrorHandler())
    respuesta = _enviar(transporte, f"{local.url}/error404")
    assert respuesta.status == 404
    assert respuesta.cuerpo == b'{"Message":"no existe"}'


def test_un_cuerpo_grande_se_lee_entero_por_partes(local: Local) -> None:
    respuesta = _enviar(TransporteUrllib(), f"{local.url}/grande")
    assert respuesta.cuerpo == bytes(range(256)) * 4096


def test_un_3xx_vuelve_crudo_y_la_credencial_no_llega_al_destino(local: Local, otro: Local) -> None:
    respuesta = _enviar(TransporteUrllib(), f"{local.url}/redirige?a={otro.url}/eco")
    assert respuesta.status == 302
    assert respuesta.cabeceras["location"] == f"{otro.url}/eco"
    assert respuesta.cuerpo == b"se mueve"
    assert otro.registro.pedidos == []


# --- Tope de tiempo ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("ruta", ["/gotea", "/gotea-cabeceras", "/mudo"])
def test_el_tope_es_total_y_un_servidor_lento_no_lo_estira(local: Local, ruta: str) -> None:
    inicio = time.monotonic()
    falla = _falla(TransporteUrllib(), local.url + ruta, timeout_s=0.5)
    duracion = time.monotonic() - inicio
    assert falla.tiempo_agotado
    assert falla.pudo_enviarse
    assert 0.4 < duracion < 2.0


def test_una_respuesta_cortada_es_falla_que_pudo_enviarse(local: Local) -> None:
    falla = _falla(TransporteUrllib(), f"{local.url}/corta")
    assert not falla.tiempo_agotado
    assert falla.pudo_enviarse


# --- Fallas antes de enviar --------------------------------------------------------------------------------------


def test_conexion_rechazada_no_se_envio() -> None:
    falla = _falla(TransporteUrllib(), f"http://127.0.0.1:{_puerto_cerrado()}/eco")
    assert not falla.pudo_enviarse
    assert not falla.tiempo_agotado


def test_un_nombre_que_no_resuelve_no_se_envio() -> None:
    falla = _falla(TransporteUrllib(), f"http://{TEXTO_DEL_PARAMETRO}.invalid/eco")
    assert not falla.pudo_enviarse


@pytest.mark.parametrize("url", ["ftp://127.0.0.1/x", "file:///etc/passwd", "sin-esquema", ""])
def test_solo_http_y_https(url: str) -> None:
    falla = _falla(TransporteUrllib(), url)
    assert not falla.pudo_enviarse


def test_una_cabecera_con_salto_de_linea_no_se_envia(local: Local) -> None:
    with pytest.raises(FallaDeRed) as info:
        _enviar(TransporteUrllib(), f"{local.url}/eco", cabeceras=[("X-Mala", f"a\r\nAuthorization: {SECRETO}")])
    _sin_rastro(info.value)
    assert not info.value.pudo_enviarse
    assert local.registro.pedidos == []


def test_las_fallas_no_dejan_la_credencial_en_el_marco_de_enviar() -> None:
    with pytest.raises(FallaDeRed) as info:
        TransporteUrllib().enviar(
            metodo="POST",
            url=f"http://127.0.0.1:{_puerto_cerrado()}/v1/{TEXTO_DEL_PARAMETRO}",
            cabeceras=[("Authorization", SECRETO)],
            cuerpo=TEXTO_DEL_PARAMETRO.encode(),
            timeout_s=5,
        )
    _sin_rastro(info.value)


# --- TLS ---------------------------------------------------------------------------------------------------------


def test_https_con_una_ca_de_confianza(local_tls: Local, certificados: Certificados) -> None:
    respuesta = _enviar(TransporteUrllib(contexto_ssl=_confia_en(certificados)), f"{local_tls.url}/eco")
    assert respuesta.status == 200
    assert json.loads(respuesta.cuerpo)["cabeceras"]["authorization"] == SECRETO


def test_un_certificado_que_no_se_verifica_es_falla_de_certificado(local_tls: Local) -> None:
    falla = _falla(TransporteUrllib(), f"{local_tls.url}/eco")
    assert isinstance(falla, FallaDeCertificado)
    assert falla.motivo == "tls"
    assert not falla.pudo_enviarse
    assert not falla.tiempo_agotado
    assert local_tls.registro.pedidos == []


# --- Proxies -----------------------------------------------------------------------------------------------------


def test_http_proxy_recibe_el_pedido_absoluto(monkeypatch: pytest.MonkeyPatch, proxy: Local) -> None:
    monkeypatch.setenv("HTTP_PROXY", proxy.url)
    respuesta = _enviar(TransporteUrllib(), "http://api.prueba.invalid/v1/eco?ambiente=0")
    assert respuesta.cuerpo == b"desde-proxy"
    assert [(m, r) for m, r, _ in proxy.registro.pedidos] == [("GET", "http://api.prueba.invalid/v1/eco?ambiente=0")]


def test_https_proxy_recibe_el_connect_y_hace_de_tunel(
    monkeypatch: pytest.MonkeyPatch, proxy: Local, local_tls: Local, certificados: Certificados
) -> None:
    monkeypatch.setenv("HTTPS_PROXY", proxy.url)
    respuesta = _enviar(TransporteUrllib(contexto_ssl=_confia_en(certificados)), f"{local_tls.url}/eco")
    assert json.loads(respuesta.cuerpo)["cabeceras"]["authorization"] == SECRETO
    assert proxy.registro.pedidos[0][:2] == ("CONNECT", f"127.0.0.1:{local_tls.puerto}")
    # La credencial va dentro del TLS: el proxy no la ve en el CONNECT.
    assert "authorization" not in proxy.registro.pedidos[0][2]


def test_un_connect_rechazado_no_se_envio(monkeypatch: pytest.MonkeyPatch, local_tls: Local) -> None:
    servidor, rechazador = _arrancar(_Rechazador)
    try:
        monkeypatch.setenv("HTTPS_PROXY", rechazador.url)
        falla = _falla(TransporteUrllib(), f"{local_tls.url}/eco")
        assert not falla.pudo_enviarse
        assert [m for m, _, _ in rechazador.registro.pedidos] == ["CONNECT"]
        assert local_tls.registro.pedidos == []
    finally:
        _detener(servidor)


def test_no_proxy_va_directo(monkeypatch: pytest.MonkeyPatch, proxy: Local, local: Local) -> None:
    monkeypatch.setenv("HTTP_PROXY", proxy.url)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    respuesta = _enviar(TransporteUrllib(), f"{local.url}/eco")
    assert respuesta.status == 200
    assert proxy.registro.pedidos == []
    assert len(local.registro.pedidos) == 1


def test_sin_variables_de_proxy_va_directo(proxy: Local, local: Local) -> None:
    _enviar(TransporteUrllib(), f"{local.url}/eco")
    assert proxy.registro.pedidos == []


# --- Hilos -------------------------------------------------------------------------------------------------------


def test_un_transporte_se_comparte_entre_32_hilos(local: Local) -> None:
    transporte = TransporteUrllib()
    barrera = threading.Barrier(32)

    def pedir(i: int) -> tuple[int, dict[str, object]]:
        barrera.wait()
        respuesta = _enviar(transporte, f"{local.url}/eco?hilo={i}", cabeceras=[("Authorization", f"{SECRETO}-{i}")])
        eco: dict[str, object] = json.loads(respuesta.cuerpo)
        return i, eco

    with ThreadPoolExecutor(max_workers=32) as hilos:
        resultados = list(hilos.map(pedir, range(32)))
    for i, eco in resultados:
        assert eco["ruta"] == f"/eco?hilo={i}"
        cabeceras = eco["cabeceras"]
        assert isinstance(cabeceras, dict)
        assert cabeceras["authorization"] == f"{SECRETO}-{i}"


# --- Piezas internas ---------------------------------------------------------------------------------------------


def test_el_tope_vencido_es_un_timeout_y_no_deja_un_tiempo_de_espera_cero() -> None:
    estado = modulo_del_transporte._Estado(time.monotonic() - 1)  # pyright: ignore[reportPrivateUsage]
    with pytest.raises(TimeoutError):
        estado.restante()


def test_el_socket_envuelto_delega_lo_que_no_controla() -> None:
    estado = modulo_del_transporte._Estado(time.monotonic() + 5)  # pyright: ignore[reportPrivateUsage]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        envuelto = modulo_del_transporte._SocketConTope(sock, estado)  # pyright: ignore[reportPrivateUsage]
        assert envuelto.getsockname == sock.getsockname
