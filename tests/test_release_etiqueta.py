"""tools/release/etiqueta.py: crea, comprueba y borra etiquetas por la API de GitHub, contra una API simulada.

Las mismas pruebas que `test/etiqueta-de-version.test.ts` del SDK de Node: crear sobre el commit, dejarla si ya existe
sobre el mismo, fallar si existe sobre otro (nunca moverla), los reintentos y la respuesta perdida, y que `borrar`
solo toque etiquetas de prueba.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "tools" / "release" / "etiqueta.py"


def _cargar() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_release_etiqueta", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


et = _cargar()

COMMIT = "a" * 40
OTRO = "b" * 40
BASE = "https://api.github.com/repos/enrolamiento/enrolamiento-python/"


class GitHub:
    """Las referencias y los objetos de etiqueta de un repositorio, con fallas inyectables por llamada."""

    def __init__(self) -> None:
        self.refs: dict[str, tuple[str, str]] = {}  # etiqueta -> (tipo, sha)
        self.tags: dict[str, str] = {}  # sha del objeto -> commit
        self.llamadas: list[tuple[str, str, dict[str, object] | None]] = []
        self.fallas: list[tuple[str, str, int | OSError]] = []  # (método, ruta, status o excepción), una vez cada una
        self.perder_respuesta: set[tuple[str, str]] = set()  # la operación se hace y la respuesta se pierde
        self.esperas: list[float] = []
        self.registro: list[str] = []
        self.cabeceras: list[dict[str, str]] = []
        self.ajena: tuple[str, str] | None = None  # (etiqueta, commit) que otro crea justo antes de la referencia

    def api(self) -> object:
        return et.Api(
            "TOKEN-DE-PRUEBA",
            "enrolamiento/enrolamiento-python",
            pedir=self.pedir,
            esperar=self.esperas.append,
            registrar=self.registro.append,
        )

    def pedir(self, metodo: str, url: str, cabeceras: Mapping[str, str], cuerpo: bytes | None) -> tuple[int, bytes]:
        assert url.startswith(BASE)
        ruta = url.removeprefix(BASE)
        datos = json.loads(cuerpo) if cuerpo is not None else None
        self.llamadas.append((metodo, ruta, datos))
        self.cabeceras.append(dict(cabeceras))
        for i, (m, r, falla) in enumerate(self.fallas):
            if m == metodo and r == ruta:
                del self.fallas[i]
                if isinstance(falla, OSError):
                    raise falla
                return falla, b""
        status, respuesta = self._atender(metodo, ruta, datos)
        if (metodo, ruta) in self.perder_respuesta:
            self.perder_respuesta.discard((metodo, ruta))
            msg = "se cortó"
            raise TimeoutError(msg)
        return status, json.dumps(respuesta).encode() if respuesta is not None else b""

    def _atender(self, metodo: str, ruta: str, datos: dict[str, str] | None) -> tuple[int, object]:  # noqa: PLR0911
        if metodo == "GET" and ruta.startswith("git/ref/tags/"):
            ref = self.refs.get(ruta.removeprefix("git/ref/tags/"))
            if ref is None:
                return 404, {"message": "Not Found"}
            return 200, {"object": {"type": ref[0], "sha": ref[1]}}
        if metodo == "GET" and ruta.startswith("git/tags/"):
            sha = ruta.removeprefix("git/tags/")
            return 200, {"object": {"type": "commit", "sha": self.tags[sha]}}
        if metodo == "POST" and ruta == "git/tags":
            assert datos is not None
            sha = f"{len(self.tags) + 1:040x}"
            self.tags[sha] = datos["object"]
            return 201, {"sha": sha}
        if metodo == "POST" and ruta == "git/refs":
            assert datos is not None
            if self.ajena is not None:
                self.refs[self.ajena[0]] = ("commit", self.ajena[1])
            nombre = datos["ref"].removeprefix("refs/tags/")
            if nombre in self.refs:
                return 422, {"message": "Reference already exists"}
            self.refs[nombre] = ("tag", datos["sha"])
            return 201, {}
        if metodo == "DELETE" and ruta.startswith("git/refs/tags/"):
            nombre = ruta.removeprefix("git/refs/tags/")
            if nombre not in self.refs:
                return 422, {"message": "Reference does not exist"}
            del self.refs[nombre]
            return 204, None
        raise AssertionError((metodo, ruta))


def test_crea_la_etiqueta_anotada_sobre_el_commit() -> None:
    gh = GitHub()
    assert et.crear(gh.api(), "v4.5.6", COMMIT, "enrolamiento 4.5.6") == "creada"
    assert [(m, r) for m, r, _ in gh.llamadas] == [
        ("GET", "git/ref/tags/v4.5.6"),
        ("POST", "git/tags"),
        ("POST", "git/refs"),
    ]
    assert gh.llamadas[1][2] == {"tag": "v4.5.6", "message": "enrolamiento 4.5.6", "object": COMMIT, "type": "commit"}
    assert et.commit_de_la_etiqueta(gh.api(), "v4.5.6") == COMMIT
    assert gh.registro == [f"v4.5.6 -> {COMMIT}"]
    cabeceras = gh.cabeceras[1]
    assert cabeceras["Authorization"] == "Bearer TOKEN-DE-PRUEBA"
    assert cabeceras["X-GitHub-Api-Version"] == "2022-11-28"
    assert cabeceras["Content-Type"] == "application/json"


def test_si_ya_existe_sobre_el_mismo_commit_la_deja() -> None:
    gh = GitHub()
    et.crear(gh.api(), "v4.5.6", COMMIT, "m")
    gh.llamadas.clear()
    assert et.crear(gh.api(), "v4.5.6", COMMIT, "m") == "ya-existia"
    assert [m for m, _, _ in gh.llamadas] == ["GET", "GET"]  # la referencia y el objeto anotado


def test_una_etiqueta_liviana_sobre_el_mismo_commit_tambien_sirve() -> None:
    gh = GitHub()
    gh.refs["v4.5.6"] = ("commit", COMMIT)
    assert et.crear(gh.api(), "v4.5.6", COMMIT, "m") == "ya-existia"


def test_si_existe_sobre_otro_commit_falla_y_no_la_mueve() -> None:
    gh = GitHub()
    et.crear(gh.api(), "v4.5.6", OTRO, "m")
    antes = dict(gh.refs)
    with pytest.raises(et.ErrorDeEtiqueta, match=f"ya existe y apunta a {OTRO}, no a {COMMIT}: no se mueve"):
        et.crear(gh.api(), "v4.5.6", COMMIT, "m")
    assert gh.refs == antes
    assert not [r for m, r, _ in gh.llamadas[3:] if m == "POST"]


def test_si_otro_la_crea_entre_medio_sobre_otro_commit_falla() -> None:
    gh = GitHub()
    gh.ajena = ("v4.5.6", OTRO)
    with pytest.raises(et.ErrorDeEtiqueta, match="no se mueve"):
        et.crear(gh.api(), "v4.5.6", COMMIT, "m")


def test_la_respuesta_perdida_al_crear_la_referencia_se_ve_como_ya_existente() -> None:
    gh = GitHub()
    gh.perder_respuesta.add(("POST", "git/refs"))
    assert et.crear(gh.api(), "v4.5.6", COMMIT, "m") == "ya-existia"
    assert et.commit_de_la_etiqueta(gh.api(), "v4.5.6") == COMMIT
    assert gh.esperas == [2.0]


def test_reintenta_la_red_429_y_5xx() -> None:
    gh = GitHub()
    gh.fallas = [
        ("GET", "git/ref/tags/v4.5.6", 502),
        ("POST", "git/tags", 429),
        ("POST", "git/tags", OSError("red")),
        ("POST", "git/refs", 500),
    ]
    assert et.crear(gh.api(), "v4.5.6", COMMIT, "m") == "creada"
    assert gh.esperas == [2.0, 2.0, 4.0, 2.0]
    assert len(gh.registro) == 5


def test_se_rinde_despues_de_cinco_intentos() -> None:
    gh = GitHub()
    gh.fallas = [("GET", "git/ref/tags/v4.5.6", 503)] * 5
    with pytest.raises(et.ErrorDeEtiqueta, match="no contestó después de 5 intentos"):
        et.crear(gh.api(), "v4.5.6", COMMIT, "m")
    assert gh.esperas == [2.0, 4.0, 8.0, 16.0]


@pytest.mark.parametrize(("ruta", "status"), [("git/tags", 403), ("git/refs", 403), ("git/refs", 422)])
def test_un_4xx_no_se_reintenta_y_falla(ruta: str, status: int) -> None:
    gh = GitHub()
    # Un 422 de la referencia sin que la etiqueta exista: no es la respuesta perdida.
    gh.fallas = [("POST", ruta, status)]
    with pytest.raises(et.ErrorDeEtiqueta, match=f"HTTP {status}"):
        et.crear(gh.api(), "v4.5.6", COMMIT, "m")
    assert gh.esperas == []


def test_no_lee_una_etiqueta_que_la_api_no_deja_leer() -> None:
    gh = GitHub()
    gh.fallas = [("GET", "git/ref/tags/v4.5.6", 403)]
    with pytest.raises(et.ErrorDeEtiqueta, match=r"no se pudo leer v4\.5\.6"):
        et.crear(gh.api(), "v4.5.6", COMMIT, "m")


def test_una_etiqueta_que_apunta_a_un_arbol_falla() -> None:
    gh = GitHub()
    gh.refs["v4.5.6"] = ("tree", COMMIT)
    with pytest.raises(et.ErrorDeEtiqueta, match="no apunta a un commit"):
        et.comprobar(gh.api(), "v4.5.6", COMMIT)


def test_un_objeto_anotado_que_no_se_puede_leer_falla() -> None:
    gh = GitHub()
    et.crear(gh.api(), "v4.5.6", COMMIT, "m")
    sha = gh.refs["v4.5.6"][1]
    gh.fallas = [("GET", f"git/tags/{sha}", 404)]
    with pytest.raises(et.ErrorDeEtiqueta, match="no se pudo leer el objeto"):
        et.comprobar(gh.api(), "v4.5.6", COMMIT)


def test_comprobar() -> None:
    gh = GitHub()
    with pytest.raises(et.ErrorDeEtiqueta, match="no existe"):
        et.comprobar(gh.api(), "v4.5.6", COMMIT)
    et.crear(gh.api(), "v4.5.6", COMMIT, "m")
    et.comprobar(gh.api(), "v4.5.6", COMMIT)
    with pytest.raises(et.ErrorDeEtiqueta, match=f"apunta a {COMMIT}, no a {OTRO}"):
        et.comprobar(gh.api(), "v4.5.6", OTRO)


@pytest.mark.parametrize(("etiqueta", "commit"), [("4.5.6", COMMIT), ("v4.5.6 x", COMMIT), ("v4.5.6", "main")])
def test_rechaza_nombres_y_commits_mal_formados_sin_llamar(etiqueta: str, commit: str) -> None:
    gh = GitHub()
    with pytest.raises(ValueError, match="tiene que"):
        et.crear(gh.api(), etiqueta, commit, "m")
    assert gh.llamadas == []


def test_borra_la_etiqueta_de_prueba() -> None:
    gh = GitHub()
    et.crear(gh.api(), "v0.0.0-prueba.123", COMMIT, "m")
    assert et.borrar_de_prueba(gh.api(), "v0.0.0-prueba.123") == "borrada"
    assert "v0.0.0-prueba.123" not in gh.refs
    assert et.borrar_de_prueba(gh.api(), "v0.0.0-prueba.123") == "no-existia"


def test_el_borrado_cuya_respuesta_se_perdio_termina_bien() -> None:
    gh = GitHub()
    et.crear(gh.api(), "v0.0.0-prueba.7", COMMIT, "m")
    gh.perder_respuesta.add(("DELETE", "git/refs/tags/v0.0.0-prueba.7"))
    assert et.borrar_de_prueba(gh.api(), "v0.0.0-prueba.7") == "no-existia"
    assert "v0.0.0-prueba.7" not in gh.refs


def test_un_borrado_rechazado_falla() -> None:
    gh = GitHub()
    et.crear(gh.api(), "v0.0.0-prueba.7", COMMIT, "m")
    gh.fallas = [("DELETE", "git/refs/tags/v0.0.0-prueba.7", 403)]
    with pytest.raises(et.ErrorDeEtiqueta, match="no se pudo borrar"):
        et.borrar_de_prueba(gh.api(), "v0.0.0-prueba.7")


@pytest.mark.parametrize(
    "etiqueta", ["v4.5.6", "v0.0.0-prueba.0", "v0.0.0-prueba.1x", "v0.0.0-prueba.", "v1.0.0-prueba.1"]
)
def test_borrar_rechaza_lo_que_no_es_de_prueba_sin_llamar(etiqueta: str) -> None:
    gh = GitHub()
    with pytest.raises(et.ErrorDeEtiqueta, match="solo se borran etiquetas de prueba"):
        et.borrar_de_prueba(gh.api(), etiqueta)
    assert gh.llamadas == []


def test_el_repr_de_la_api_no_muestra_el_token() -> None:
    assert "TOKEN-DE-PRUEBA" not in repr(GitHub().api())


def test_el_cliente_por_omision_solo_habla_https() -> None:
    with pytest.raises(OSError, match="solo https"):
        et._pedir_por_urllib("GET", "http://api.github.com/", {}, None)


# --- La línea de comandos -------------------------------------------------------------------------------------------


def test_principal_crea_comprueba_y_borra(capsys: pytest.CaptureFixture[str]) -> None:
    gh = GitHub()
    api = gh.api()
    etiqueta = "v0.0.0-prueba.42"
    assert et.principal(["crear", etiqueta, COMMIT, "prueba"], {}, api) == 0
    assert et.principal(["existe", etiqueta, COMMIT], {}, api) == 0
    assert et.principal(["existe", etiqueta, OTRO], {}, api) == 1
    assert "etiqueta: " in capsys.readouterr().err
    assert et.principal(["borrar", etiqueta], {}, api) == 0
    assert et.principal(["existe", etiqueta, COMMIT], {}, api) == 1
    assert et.principal(["crear", "v4.5.6", "main", "m"], {}, api) == 2


@pytest.mark.parametrize(
    ("argumentos", "entorno"),
    [
        ([], {"GH_TOKEN": "t", "GITHUB_REPOSITORY": "a/b"}),
        (["crear", "v4.5.6", COMMIT], {"GH_TOKEN": "t", "GITHUB_REPOSITORY": "a/b"}),
        (["mover", "v4.5.6"], {"GH_TOKEN": "t", "GITHUB_REPOSITORY": "a/b"}),
        (["borrar", "v0.0.0-prueba.1"], {"GITHUB_REPOSITORY": "a/b"}),
        (["borrar", "v0.0.0-prueba.1"], {"GH_TOKEN": "t", "GITHUB_REPOSITORY": "a"}),
        (["borrar", "v0.0.0-prueba.1"], {"GH_TOKEN": "t", "GITHUB_REPOSITORY": "a/b/c"}),
    ],
)
def test_principal_sin_argumentos_o_variables_sale_con_2(
    argumentos: list[str], entorno: dict[str, str], capsys: pytest.CaptureFixture[str]
) -> None:
    assert et.principal(argumentos, entorno) == 2
    assert capsys.readouterr().err.startswith("Uso:")


def test_la_linea_de_comandos_sin_token_sale_con_2() -> None:
    entorno = {k: v for k, v in os.environ.items() if k not in {"GH_TOKEN", "GITHUB_REPOSITORY"}}
    resultado = subprocess.run(
        [sys.executable, "-X", "utf8", "-I", str(SCRIPT), "borrar", "v0.0.0-prueba.1"],
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
        env=entorno,
    )
    assert resultado.returncode == 2
    assert resultado.stderr.startswith("Uso:")


def test_la_linea_de_comandos_rechaza_sin_red_lo_que_no_es_de_prueba() -> None:
    entorno = {**os.environ, "GH_TOKEN": "t", "GITHUB_REPOSITORY": "a/b", "GITHUB_API_URL": "https://127.0.0.1:9"}
    resultado = subprocess.run(
        [sys.executable, "-X", "utf8", "-I", str(SCRIPT), "borrar", "v4.5.6"],
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
        env=entorno,
    )
    assert resultado.returncode == 1
    assert "solo se borran etiquetas de prueba" in resultado.stderr
