"""Cada bloque de código del README se ejecuta, o dice por qué no.

El README se publica en PyPI y es lo primero que copia un integrador: un ejemplo que no corre es un error del SDK.
Esta prueba ejecuta cada bloque `` ```python `` en un espacio de nombres propio, en una carpeta temporal (con un
`certificado.pfx` de mentira), con las variables de entorno que el README nombra y sin red: el transporte por omisión
se cambia por uno que responde el ejemplo 200 del contrato (`contract/openapi.json`) de la operación pedida, así que
un ejemplo que arma una ruta que el contrato no tiene falla. Después llama a las funciones `test_*` que el bloque
define. Los de Django, Flask y FastAPI corren con módulos de mentira para esos marcos (el SDK no depende de ellos), y
su vista se llama con una entrega firmada y con una que no lo está.

Un bloque que no se puede ejecutar (un comando de la consola, uno que necesita una dependencia que el SDK no tiene)
lleva justo antes, en su propia línea, `<!-- readme: no se ejecuta: <la razón> -->`: no se ve en GitHub ni en PyPI.
"""

from __future__ import annotations

import asyncio
import inspect
import json
import re
import sys
import types
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, cast
from urllib.parse import urlsplit

import pytest

from enrolamiento import webhooks
from enrolamiento._nucleo import ejecutor as modulo_ejecutor
from enrolamiento.transporte import Respuesta

RAIZ = Path(__file__).resolve().parent.parent
README = RAIZ / "README.md"
CONTRATO = RAIZ / "contract" / "openapi.json"
SECRETO_DE_WEBHOOKS = "secreto-de-prueba-del-readme"

_CERCA = re.compile(r"^(`{3,})([A-Za-z0-9_+-]*)[ \t]*$")
_NO_SE_EJECUTA = re.compile(r"^<!-- readme: no se ejecuta: (\S.*\S) -->$")


# --------------------------------------------------------------------------------------------------------------------
# Los bloques
# --------------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Bloque:
    linea: int
    lenguaje: str
    codigo: str
    seccion: str
    razon: str | None

    @property
    def nombre(self) -> str:
        return f"README.md:{self.linea} ({self.seccion})"


def bloques(texto: str) -> list[Bloque]:
    """Los bloques cercados con ``` del README, con su sección y la razón para no ejecutarlos si la tiene."""
    resultado: list[Bloque] = []
    lineas = texto.split("\n")
    seccion = ""
    i = 0
    while i < len(lineas):
        linea = lineas[i]
        if linea.startswith("#"):
            seccion = linea.lstrip("#").strip()
        apertura = _CERCA.match(linea)
        if apertura is None:
            i += 1
            continue
        cerca, lenguaje = apertura.group(1), apertura.group(2)
        fin = next((j for j in range(i + 1, len(lineas)) if lineas[j].rstrip() == cerca), None)
        assert fin is not None, f"README.md:{i + 1}: un bloque sin cerrar"
        anterior = lineas[i - 1] if i > 0 else ""
        marca = _NO_SE_EJECUTA.match(anterior)
        codigo = "\n".join(lineas[i + 1 : fin]) + "\n"
        resultado.append(Bloque(i + 1, lenguaje, codigo, seccion, None if marca is None else marca.group(1)))
        i = fin + 1
    return resultado


BLOQUES = bloques(README.read_text(encoding="utf-8"))
EJECUTABLES = [b for b in BLOQUES if b.razon is None]


def test_cada_bloque_se_ejecuta_o_dice_por_que_no() -> None:
    for bloque in BLOQUES:
        assert bloque.razon is not None or bloque.lenguaje == "python", (
            f"{bloque.nombre}: un bloque `{bloque.lenguaje}` que no se ejecuta necesita, en la línea anterior, "
            "`<!-- readme: no se ejecuta: <la razón> -->`."
        )
    assert len(EJECUTABLES) >= 12
    assert len(BLOQUES) - len(EJECUTABLES) <= 4


def test_la_lectura_de_los_bloques() -> None:
    texto = (
        "# Uno\n\n```python\nprint(1)\n```\n\n## Dos\n<!-- readme: no se ejecuta: es la consola -->\n"
        "```sh\nls\n```\n````md\n```python\nno es un bloque aparte\n```\n````\n"
    )

    leidos = bloques(texto)

    assert [(b.linea, b.lenguaje, b.seccion, b.razon) for b in leidos] == [
        (3, "python", "Uno", None),
        (9, "sh", "Dos", "es la consola"),
        (12, "md", "Dos", None),
    ]
    assert leidos[0].codigo == "print(1)\n"
    assert leidos[2].codigo == "```python\nno es un bloque aparte\n```\n"


def test_los_enlaces_son_absolutos() -> None:
    """PyPI muestra el README fuera del repositorio: un enlace relativo no lleva a ningún lado."""
    texto = README.read_text(encoding="utf-8")
    enlaces = re.findall(r"\]\(([^)\s]+)\)", texto)

    assert enlaces
    relativos = [e for e in enlaces if not e.startswith(("https://", "#"))]
    assert relativos == []
    for enlace in enlaces:
        if enlace.startswith("https://github.com/enrolamiento/enrolamiento-python/blob/main/"):
            ruta = enlace.removeprefix("https://github.com/enrolamiento/enrolamiento-python/blob/main/")
            assert (RAIZ / ruta).is_file(), enlace


def test_los_anclas_existen() -> None:
    texto = README.read_text(encoding="utf-8")
    titulos = {
        re.sub(r"[^\w\- ]", "", t.strip().lower()).replace(" ", "-") for t in re.findall(r"^#+ (.+)$", texto, re.M)
    }

    anclas = set(re.findall(r"\]\(#([^)]+)\)", texto))

    assert anclas
    assert anclas <= titulos


# --------------------------------------------------------------------------------------------------------------------
# El transporte con los ejemplos del contrato
# --------------------------------------------------------------------------------------------------------------------


def _ejemplos_del_contrato() -> list[tuple[str, re.Pattern[str], object]]:
    contrato = cast("dict[str, Any]", json.loads(CONTRATO.read_text(encoding="utf-8")))
    rutas: list[tuple[str, re.Pattern[str], object]] = []
    for ruta, operaciones in cast("dict[str, dict[str, Any]]", contrato["paths"]).items():
        partes = re.split(r"(\{[^}]+\})", ruta)
        patron = re.compile("".join("[^/]+" if p.startswith("{") else re.escape(p) for p in partes))
        for metodo, operacion in operaciones.items():
            if not isinstance(operacion, dict) or "responses" not in operacion:
                continue
            respuesta = cast("dict[str, Any]", operacion)["responses"].get("200", {})
            json_ = respuesta.get("content", {}).get("application/json", {})
            otros = [e.get("value") for e in json_.get("examples", {}).values()]
            rutas.append((metodo.upper(), patron, json_.get("example", otros[0] if otros else None)))
    return rutas


@dataclass
class TransporteDeEjemplos:
    """Responde el ejemplo 200 del contrato de la operación pedida; un 404 si el pedido no es de ninguna."""

    ejemplos: list[tuple[str, re.Pattern[str], object]] = field(default_factory=_ejemplos_del_contrato)
    pedidos: list[tuple[str, str]] = field(default_factory=list[tuple[str, str]])

    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        del cuerpo, timeout_s
        partes = urlsplit(url)
        assert partes.netloc in ("api.enrolamiento.cl", "sandbox.enrolamiento.cl"), url
        assert any(nombre == "Authorization" for nombre, _ in cabeceras)
        self.pedidos.append((metodo, partes.path))
        ejemplos = [e for m, p, e in self.ejemplos if m == metodo and p.fullmatch(partes.path)]
        if not ejemplos:
            return Respuesta(404, {"content-type": "application/json"}, b'{"Message":"no es una ruta del contrato"}')
        cuerpo_json = b"" if ejemplos[0] is None else json.dumps(ejemplos[0]).encode()
        return Respuesta(200, {"content-type": "application/json"}, cuerpo_json)


# --------------------------------------------------------------------------------------------------------------------
# Django, Flask y FastAPI de mentira
# --------------------------------------------------------------------------------------------------------------------


@dataclass
class PedidoDeMentira:
    """Lo que las vistas del README leen del pedido de Django y de Flask."""

    body: bytes
    headers: Mapping[str, str]
    method: str = "POST"

    def get_data(self) -> bytes:
        return self.body


@dataclass
class PedidoDeFastApi:
    """El `Request` de FastAPI (Starlette): el cuerpo se lee con `await request.body()`."""

    cuerpo: bytes
    headers: Mapping[str, str]

    async def body(self) -> bytes:
        return self.cuerpo


class _RespuestaDeMentira:
    def __init__(self, content: object = b"", status: int = 200, status_code: int | None = None) -> None:
        del content
        self.status_code = status if status_code is None else status_code


class _AplicacionDeMentira:
    def __init__(self, *args: object) -> None:
        del args

    def post(self, ruta: str, **opciones: object) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
        del ruta, opciones
        return lambda vista: vista


class _PedidoActual:
    """El `request` global de Flask: delega en el pedido que la prueba fija."""

    actual: PedidoDeMentira | None = None

    def __getattr__(self, nombre: str) -> Any:  # noqa: ANN401 — delega en cualquier atributo
        return getattr(self.actual, nombre)


def _identidad(vista: Callable[..., Any]) -> Callable[..., Any]:
    return vista


def _modulo(nombre: str, **atributos: object) -> ModuleType:
    modulo = ModuleType(nombre)
    for clave, valor in atributos.items():
        setattr(modulo, clave, valor)
    return modulo


FLASK_REQUEST = _PedidoActual()
MARCOS_DE_MENTIRA = {
    "django": _modulo("django"),
    "django.http": _modulo("django.http", HttpRequest=PedidoDeMentira, HttpResponse=_RespuestaDeMentira),
    "django.views": _modulo("django.views"),
    "django.views.decorators": _modulo("django.views.decorators"),
    "django.views.decorators.csrf": _modulo("django.views.decorators.csrf", csrf_exempt=_identidad),
    "django.views.decorators.http": _modulo("django.views.decorators.http", require_POST=_identidad),
    "flask": _modulo("flask", Flask=_AplicacionDeMentira, request=FLASK_REQUEST),
    "fastapi": _modulo("fastapi", FastAPI=_AplicacionDeMentira, Request=PedidoDeFastApi, Response=_RespuestaDeMentira),
}


def _llamar_vista(vista: Callable[..., Any], marco: str, pedido: PedidoDeMentira) -> int:
    """El status que responde la vista del README a `pedido`."""
    if marco == "flask":
        FLASK_REQUEST.actual = pedido
        resultado = vista()
        return cast("tuple[str, int]", resultado)[1]
    if marco == "fastapi":
        de_fastapi = PedidoDeFastApi(pedido.body, pedido.headers)
        return cast("_RespuestaDeMentira", asyncio.run(vista(de_fastapi))).status_code
    return cast("_RespuestaDeMentira", vista(pedido)).status_code


# --------------------------------------------------------------------------------------------------------------------
# La ejecución
# --------------------------------------------------------------------------------------------------------------------


def _no_dormir(ms: int) -> None:
    del ms


@pytest.fixture
def entorno(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> TransporteDeEjemplos:
    transporte = TransporteDeEjemplos()
    monkeypatch.setattr(modulo_ejecutor, "_transporte_por_omision", lambda: transporte)
    monkeypatch.setattr(modulo_ejecutor, "_dormir", _no_dormir)
    monkeypatch.setenv("ENROLAMIENTO_USUARIO", "11111111-1")
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "apikey-de-prueba-del-readme")
    monkeypatch.setenv("ENROLAMIENTO_WEBHOOK_SECRETO", SECRETO_DE_WEBHOOKS)
    monkeypatch.setenv("CLAVE_DEL_PFX", "clave-de-prueba")
    (tmp_path / "certificado.pfx").write_bytes(b"no es un PFX de verdad")
    monkeypatch.chdir(tmp_path)
    for nombre, modulo in MARCOS_DE_MENTIRA.items():
        monkeypatch.setitem(sys.modules, nombre, modulo)
    return transporte


@pytest.mark.parametrize("bloque", EJECUTABLES, ids=[b.nombre for b in EJECUTABLES])
def test_el_bloque_se_ejecuta(
    bloque: Bloque,
    entorno: TransporteDeEjemplos,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # El bloque corre como un módulo registrado: `dataclasses` busca el módulo de la clase en `sys.modules`
    # (hasta 3.14 falla si no está).
    modulo = types.ModuleType("__readme__")
    monkeypatch.setitem(sys.modules, "__readme__", modulo)
    espacio: dict[str, Any] = modulo.__dict__

    exec(compile(bloque.codigo, bloque.nombre, "exec"), espacio)  # noqa: S102 — el código es el del README

    for nombre, valor in list(espacio.items()):
        if nombre.startswith("test_") and inspect.isfunction(valor):
            valor()
    vista = espacio.get("webhook_enrolamiento")
    if vista is not None:
        marco = next(m for m in ("django", "flask", "fastapi") if f"from {m}" in bloque.codigo)
        cuerpo = json.dumps({"id": "evt_1", "evento": "certificacion.finalizada", "rut": "11111111-1"}).encode()
        firmadas = webhooks.firmar(cuerpo, SECRETO_DE_WEBHOOKS)
        assert _llamar_vista(vista, marco, PedidoDeMentira(cuerpo, firmadas)) == 204
        assert _llamar_vista(vista, marco, PedidoDeMentira(cuerpo + b" ", firmadas)) == 401
        assert _llamar_vista(vista, marco, PedidoDeMentira(cuerpo, {})) == 401
    # Ningún pedido de un ejemplo cae fuera del contrato: el transporte respondería 404 y el ejemplo lanzaría, salvo
    # que lo atrape; así se ve igual.
    assert all(re.match(r"/v1/", ruta) for _, ruta in entorno.pedidos), entorno.pedidos
    capsys.readouterr()


def test_los_ejemplos_que_llaman_a_la_api_llegan_al_transporte(entorno: TransporteDeEjemplos) -> None:
    """El transporte de ejemplos es el que usan los bloques: sin él, irían a la red."""
    primero = next(b for b in EJECUTABLES if b.seccion == "Primera llamada")

    exec(compile(primero.codigo, primero.nombre, "exec"), {"__name__": "__readme__"})  # noqa: S102

    assert entorno.pedidos == [
        ("GET", "/v1/certificaciones/stats"),
        ("GET", "/v1/certificaciones/11111111-1/consultar"),
    ]
