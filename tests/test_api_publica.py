"""La API pública vigilada (decisión 9 del spec): `__all__`, la foto de `tools/api_publica.py` y las pruebas de tipos.

- `tests/api_publica.txt` es la foto de lo que un integrador puede usar. Si cambia, esta prueba falla hasta que se
  actualiza a propósito (`uv run python tools/api_publica.py --actualizar`), y el diff queda en el pull request.
- mypy y pyright estrictos aceptan un uso correcto de lo exportado (el cliente, las opciones, los errores, los
  webhooks y el transporte) y rechazan, línea por línea, cada uso incorrecto marcado con `# mal`. Lo generado (los
  métodos de los grupos y sus parámetros) tiene su propia prueba de tipos en `tests/test_generador.py`.
"""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

import enrolamiento
from enrolamiento import transporte, webhooks
from test_generador import lineas_con_error, mypy, pyright

RAIZ = Path(__file__).resolve().parent.parent
HERRAMIENTA = RAIZ / "tools" / "api_publica.py"
FOTO = RAIZ / "tests" / "api_publica.txt"


def _herramienta() -> ModuleType:
    spec = importlib.util.spec_from_file_location("api_publica", HERRAMIENTA)
    assert spec is not None
    assert spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


# --------------------------------------------------------------------------------------------------------------------
# __all__ y la foto
# --------------------------------------------------------------------------------------------------------------------


def test_todo_lo_publico_del_paquete_esta_en_all_una_vez() -> None:
    publicos = {nombre for nombre in vars(enrolamiento) if not nombre.startswith("_")}

    assert publicos == set(enrolamiento.__all__)
    assert len(enrolamiento.__all__) == len(set(enrolamiento.__all__))


@pytest.mark.parametrize("modulo", [enrolamiento, webhooks, transporte], ids=lambda m: m.__name__)
def test_cada_nombre_de_all_existe_y_es_del_sdk(modulo: ModuleType) -> None:
    for nombre in modulo.__all__:
        objeto: object = getattr(modulo, nombre)
        origen = getattr(objeto, "__module__", None) or getattr(objeto, "__name__", "enrolamiento")
        assert isinstance(origen, str)
        assert origen.split(".")[0] == "enrolamiento", nombre


def test_la_foto_de_la_api_publica_esta_al_dia() -> None:
    """Si falla: revise el diff (¿rompe a alguien?), anótelo en el CHANGELOG y corra
    `uv run python tools/api_publica.py --actualizar`."""
    actual: str = _herramienta().foto()

    assert actual == FOTO.read_text(encoding="utf-8")


def test_la_foto_no_lleva_la_version_ni_nada_privado() -> None:
    texto = FOTO.read_text(encoding="utf-8")

    assert f"'{enrolamiento.VERSION}'" not in texto
    assert f"'{enrolamiento.VERSION_DEL_CONTRATO}'" not in texto
    assert "_para_pruebas" not in texto
    assert "_ejecutor" not in texto
    # Lo que la foto tiene que mostrar: los nombres del contrato y las opciones por nombre.
    assert "    tipoDocumento: int (requerido)" in texto
    assert "    consultar_sii: str" in texto
    assert "__init__(*, usuario: str | None = None, apikey: str | None = None, ambiente: int | None = None," in texto


@pytest.mark.parametrize(
    ("argumentos", "codigo"),
    [(["--check"], 0), (["--otra"], 2), (["--check", "--actualizar"], 2)],
)
def test_la_herramienta_por_la_linea_de_comandos(argumentos: list[str], codigo: int) -> None:
    proceso = subprocess.run(
        [sys.executable, "-X", "utf8", str(HERRAMIENTA), *argumentos],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert proceso.returncode == codigo, proceso.stderr
    if codigo == 2:
        assert "Uso:" in proceso.stderr


def test_el_check_falla_si_la_foto_difiere(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    herramienta = _herramienta()
    otra = tmp_path / "api_publica.txt"
    otra.write_text("otra cosa\n", encoding="utf-8")
    monkeypatch.setattr(herramienta, "FOTO", otra)
    monkeypatch.setattr(herramienta, "RAIZ", tmp_path)

    assert herramienta.main(["--check"]) == 1
    assert herramienta.main(["--actualizar"]) == 0
    assert herramienta.main(["--check"]) == 0
    assert otra.read_text(encoding="utf-8") == FOTO.read_text(encoding="utf-8")


def test_los_tipos_se_escriben_igual_en_todas_las_versiones() -> None:
    from collections.abc import Mapping
    from typing import ForwardRef, Literal, NotRequired

    tipo = _herramienta().tipo

    assert tipo(int | None) == "int | None"
    assert tipo(Mapping[str, str | None]) == "Mapping[str, str | None]"
    assert tipo(Literal[0, 1]) == "Literal[0, 1]"
    assert tipo(NotRequired[int]) == "NotRequired[int]"
    assert tipo(ForwardRef("Certificado | None")) == "Certificado | None"
    assert tipo("Respuesta") == "Respuesta"
    assert tipo(None) == "None"


# --------------------------------------------------------------------------------------------------------------------
# Pruebas de tipos negativas sobre lo exportado
# --------------------------------------------------------------------------------------------------------------------

PREAMBULO = """\
from collections.abc import Sequence

from enrolamiento import (
    URL_DEL_SANDBOX,
    VERSION,
    VERSION_DEL_CONTRATO,
    Ambiente,
    ClienteEnrolamiento,
    EnrolamientoError,
    ErrorDeApi,
    ErrorDeConexion,
    ErrorDeLimite,
    OpcionesDeLlamada,
    webhooks,
)
from enrolamiento.transporte import FallaDeRed, Respuesta, Transporte


class MiTransporte:
    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        return Respuesta(status=200, cabeceras={"content-type": "application/json"}, cuerpo=b"{}")


class TransporteMalo:
    def enviar(self, metodo: str, url: str) -> bytes:
        return b""


cliente = ClienteEnrolamiento(ambiente=Ambiente.HOMOLOGACION)
importados = (URL_DEL_SANDBOX, VERSION, VERSION_DEL_CONTRATO, EnrolamientoError, ErrorDeConexion, ErrorDeLimite)


def un_error() -> ErrorDeApi:
    return ErrorDeApi(
        operacion="caf_v1_listar",
        status=500,
        codigo=None,
        subcodigo=None,
        mensaje="",
        reintentable=None,
        cabeceras={},
        cuerpo="",
    )
"""

USO_CORRECTO = (
    PREAMBULO
    + """

mio: Transporte = MiTransporte()
otro = ClienteEnrolamiento(
    usuario="11111111-1",
    apikey="de-prueba",
    ambiente=0,
    url_base=URL_DEL_SANDBOX,
    timeout_ms=20000,
    max_reintentos=0,
    espera_maxima_ms=70000,
    cabeceras={"User-Agent": "mi-erp/2.3", "X-Quitar": None},
    transporte=mio,
)
opciones: OpcionesDeLlamada = {"timeout_ms": 1000, "max_reintentos": 0, "cabeceras": {"X-Traza": "abc"}}
version: str = VERSION + VERSION_DEL_CONTRATO + ClienteEnrolamiento.VERSION + ClienteEnrolamiento.URL_DEL_SANDBOX

try:
    otro.caf.listar(rut="11111111-1", tipoDocumento=33, opciones=opciones)
except ErrorDeLimite as e:
    espera: int = e.reintentar_en_ms
except ErrorDeApi as e:
    status: int = e.status
    codigo: str | None = e.codigo
    subcodigo: str | None = e.subcodigo
    mensaje: str = e.mensaje
    reintentable: str | None = e.reintentable
    operacion: str = e.operacion
    ayuda: str = e.url_de_ayuda
    recibidas: dict[str, str] = e.cabeceras
    cuerpo: str = e.cuerpo
except ErrorDeConexion as e:
    agotado: bool = e.tiempo_agotado
    cual: str | None = e.operacion
except EnrolamientoError as e:
    texto: str = str(e)

estado = cliente.portabilidad.estado(rut="11111111-1", opciones={"max_reintentos": 0})
if estado is not None:
    pantalla: str | None = estado.get("pantalla")
    siguiente: int | None = estado.get("siguiente_consulta_en")
    avance = estado.get("avance")
    copiados: int | None = avance.get("completos") if avance is not None else None

firmadas: dict[str, str] = webhooks.firmar(b'{"evento":"prueba"}', "secreto", "2026-11-30T09:00:00-03:00")
evento: dict[str, object] = webhooks.verificar(
    b'{"evento":"prueba"}', firmadas, secreto="secreto", tolerancia_ms=1000, ahora=0
)
tambien = webhooks.verificar('{"evento":"prueba"}', {"X-Enrolamiento-Fecha": "x"})
nombre: object = evento.get("evento")


def falla() -> FallaDeRed:
    return FallaDeRed(tiempo_agotado=False, pudo_enviarse=False, motivo="tls")
"""
)

# Cada línea marcada con `# mal` tiene que dar al menos un error en mypy y en pyright; las demás, ninguno.
USO_INCORRECTO = (
    PREAMBULO
    + """
from enrolamiento import Caf  # mal: los grupos no se exportan
ClienteEnrolamiento("11111111-1", "de-prueba", 0)  # mal: las opciones van por nombre
ClienteEnrolamiento(ambiente=0, timeoutMs=1000)  # mal: opción en camelCase
ClienteEnrolamiento(ambiente="0")  # mal: ambiente es el entero 0 o 1, no un texto
ClienteEnrolamiento(ambiente=0, timeout_ms=1.5)  # mal: milisegundos enteros
ClienteEnrolamiento(ambiente=0, cabeceras={"X-Numero": 1})  # mal: los valores de las cabeceras son texto
ClienteEnrolamiento(ambiente=0, transporte=TransporteMalo())  # mal: no cumple Transporte
ClienteEnrolamiento(ambiente=0, dormir=None)  # mal: los sustitutos son de _para_pruebas
cliente.caf = cliente.caf  # mal: los grupos son de solo lectura
opciones: OpcionesDeLlamada = {"timeout_ms": 1, "espera_maxima_ms": 1}  # mal: espera_maxima_ms es del cliente
cliente.caf.listar(rut="1", tipoDocumento=33, opciones={"max_reintentos": "2"})  # mal: max_reintentos es int
cliente.portabilidad.estado(rut=11111111)  # mal: el RUT es un texto
cliente.portabilidad.estado(rut="11111111-1", ambiente=0)  # mal: estado no recibe ambiente
paso: str | None = (cliente.portabilidad.estado(rut="11111111-1") or {}).get("paso")  # mal: paso es int
ErrorDeApi(operacion="caf_v1_listar", status=500)  # mal: faltan campos
ErrorDeConexion("caf_v1_listar", True)  # mal: los campos van por nombre
codigo: int = un_error().codigo  # mal: codigo es str | None
cabeceras: dict[str, int] = un_error().cabeceras  # mal: las cabeceras son texto
webhooks.verificar({"evento": "prueba"}, {})  # mal: el cuerpo va crudo, sin parsear
webhooks.verificar(b"{}", {}, "secreto")  # mal: secreto solo por nombre
webhooks.verificar(b"{}", {}, tolerancia_ms=1.5)  # mal: milisegundos enteros
evento: dict[str, str] = webhooks.verificar(b"{}", {})  # mal: devuelve dict[str, object]
webhooks.firmar(b"{}", None)  # mal: el secreto es un texto
Respuesta(status="200", cabeceras={}, cuerpo=b"")  # mal: status es int
Respuesta(200, {}, "texto")  # mal: el cuerpo son bytes
FallaDeRed(tiempo_agotado=True)  # mal: falta pudo_enviarse
FallaDeRed(tiempo_agotado=True, pudo_enviarse=False, motivo="dns")  # mal: el único motivo es tls
malo: Transporte = TransporteMalo()  # mal: no cumple Transporte
"""
)


def _marcadas() -> set[int]:
    return {i for i, linea in enumerate(USO_INCORRECTO.splitlines(), start=1) if "# mal" in linea}


@pytest.fixture(scope="module")
def raiz_de_tipos(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Una copia del paquete, y los dos usos al lado."""
    raiz = tmp_path_factory.mktemp("tipos_publicos")
    shutil.copytree(RAIZ / "src" / "enrolamiento", raiz / "enrolamiento", ignore=shutil.ignore_patterns("__pycache__"))
    (raiz / "uso_correcto.py").write_text(USO_CORRECTO, encoding="utf-8")
    (raiz / "uso_incorrecto.py").write_text(USO_INCORRECTO, encoding="utf-8")
    return raiz


def test_mypy_estricto_acepta_el_uso_correcto(raiz_de_tipos: Path) -> None:
    salida = mypy(raiz_de_tipos, raiz_de_tipos / "uso_correcto.py")

    assert "error" not in salida, salida


def test_mypy_estricto_rechaza_cada_uso_incorrecto(raiz_de_tipos: Path) -> None:
    archivo = raiz_de_tipos / "uso_incorrecto.py"
    salida = mypy(raiz_de_tipos, archivo)

    assert lineas_con_error(salida, archivo) == _marcadas(), salida


def test_pyright_estricto_acepta_el_uso_correcto(raiz_de_tipos: Path) -> None:
    salida = pyright(raiz_de_tipos, raiz_de_tipos / "uso_correcto.py")

    assert "0 errors" in salida, salida


def test_pyright_estricto_rechaza_cada_uso_incorrecto(raiz_de_tipos: Path) -> None:
    archivo = raiz_de_tipos / "uso_incorrecto.py"
    salida = pyright(raiz_de_tipos, archivo)

    assert lineas_con_error(salida, archivo) == _marcadas(), salida
