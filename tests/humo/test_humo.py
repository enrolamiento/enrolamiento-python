"""El script del humo (`humo.py`) contra un servidor local que responde los ejemplos 200 del contrato, como Prism.

Así se prueba el script en cada corrida, sin Node ni Prism: que arme los pedidos de operaciones reales del contrato
(rutas y métodos de `contract/openapi.json`), que compare lo que el ejemplo trae, y que falle (código 1) cuando el
servidor no responde lo esperado. La CI lo corre además contra Prism de verdad (`verify.yml`) y contra el sandbox
(`humo-sandbox.yml`).
"""

from __future__ import annotations

import http.server
import io
import json
import re
import threading
from collections.abc import Iterator
from pathlib import Path
from typing import Any, ClassVar, cast

import pytest

import humo

CONTRATO = Path(__file__).resolve().parents[2] / "contract" / "openapi.json"


def _rutas_del_contrato() -> list[tuple[str, re.Pattern[str], object]]:
    """(método, ruta como regex, ejemplo 200) de cada operación del contrato."""
    contrato = cast("dict[str, Any]", json.loads(CONTRATO.read_text(encoding="utf-8")))
    rutas: list[tuple[str, re.Pattern[str], object]] = []
    for ruta, operaciones in cast("dict[str, dict[str, Any]]", contrato["paths"]).items():
        patron = re.compile(
            "".join("[^/]+" if p.startswith("{") else re.escape(p) for p in re.split(r"(\{[^}]+\})", ruta))
        )
        for metodo, operacion in operaciones.items():
            if not isinstance(operacion, dict) or "responses" not in operacion:
                continue
            respuesta = cast("dict[str, Any]", operacion)["responses"].get("200", {})
            json_ = respuesta.get("content", {}).get("application/json", {})
            # `example`, o el primero de `examples`, como Prism.
            ejemplos = [e.get("value") for e in json_.get("examples", {}).values()]
            ejemplo = json_.get("example", ejemplos[0] if ejemplos else None)
            rutas.append((metodo.upper(), patron, ejemplo))
    return rutas


class _Servidor(http.server.ThreadingHTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), _Atencion)
        self.status = 200
        self.recibidos: list[tuple[str, str, str | None]] = []

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}"


class _Atencion(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server: _Servidor  # type: ignore[mutable-override]  # el servidor de este archivo
    RUTAS: ClassVar = _rutas_del_contrato()

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002 — la firma de http.server
        pass

    def _atender(self) -> None:
        largo = int(self.headers.get("Content-Length") or "0")
        self.rfile.read(largo)
        ruta = self.path.split("?", 1)[0]
        self.server.recibidos.append((self.command, ruta, self.headers.get("Authorization")))
        ejemplos = [e for m, p, e in self.RUTAS if m == self.command and p.fullmatch(ruta)]
        if not ejemplos or self.headers.get("Authorization") is None:
            status, cuerpo = 404, b'{"Message":"no es una operacion del contrato"}'
        elif self.server.status != 200:
            status, cuerpo = self.server.status, b"ERROR_DE_PRUEBA: el servidor de prueba falla a proposito"
        else:
            status, cuerpo = 200, json.dumps(ejemplos[0]).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(cuerpo)

    do_GET = do_POST = do_PUT = do_DELETE = _atender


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


def test_contra_los_ejemplos_del_contrato_pasa(servidor: _Servidor) -> None:
    salida = io.StringIO()

    codigo = humo.main(["--prism", servidor.url], salida)

    assert codigo == 0, salida.getvalue()
    assert salida.getvalue().count("ok ") == len(humo.CONTRA_PRISM)
    # Una operación por grupo del cliente, cada una por la red y con la credencial.
    grupos = {nombre.split(".")[0] for nombre in humo.CONTRA_PRISM}
    assert grupos == {"caf", "certificaciones", "certificados", "empresas", "portabilidad", "respaldos"}
    assert len(servidor.recibidos) == len(humo.CONTRA_PRISM)
    assert all(
        autorizacion is not None and autorizacion.startswith("Basic ") for *_, autorizacion in servidor.recibidos
    )


def test_si_el_servidor_falla_el_humo_falla(servidor: _Servidor) -> None:
    servidor.status = 500
    salida = io.StringIO()

    codigo = humo.main(["--prism", servidor.url], salida)

    assert codigo == 1
    assert salida.getvalue().count("FALLA ") == len(humo.CONTRA_PRISM)
    assert "ErrorDeNegocio" in salida.getvalue()


def test_una_respuesta_que_no_es_la_del_ejemplo_es_una_falla(servidor: _Servidor) -> None:
    del servidor
    salida = io.StringIO()

    codigo = humo.correr("http://127.0.0.1:9", {"caf.listar": lambda _: humo.exigir(False, "a propósito")}, salida)

    assert codigo == 1
    assert "FALLA  caf.listar: respuesta inesperada: a propósito" in salida.getvalue()


def test_el_sandbox(servidor: _Servidor, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(humo, "URL_DEL_SANDBOX", servidor.url)
    salida = io.StringIO()

    assert humo.main(["--sandbox"], salida) == 0, salida.getvalue()
    assert servidor.recibidos == [("GET", "/v1/certificaciones/stats", servidor.recibidos[0][2])]


@pytest.mark.parametrize("argumentos", [[], ["--prism"], ["--prism", "127.0.0.1:4010"], ["--sandbox", "x"], ["--otra"]])
def test_argumentos_que_no_sirven_salen_con_dos(argumentos: list[str], capsys: pytest.CaptureFixture[str]) -> None:
    assert humo.main(argumentos, io.StringIO()) == 2
    assert "Uso:" in capsys.readouterr().err
