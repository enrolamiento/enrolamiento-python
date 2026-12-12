"""tools/release/notas.py y tools/release/publicar_borradores.py, por la línea de comandos, como los corren los flujos.

`notas.py` saca el texto del GitHub Release y comprueba que la versión esté fechada (job `checks` de release.yml);
`publicar_borradores.py` decide qué borradores publica publicar-borradores.yml. Los dos se corren con `python -I`.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
NOTAS = RAIZ / "tools" / "release" / "notas.py"
BORRADORES = RAIZ / "tools" / "release" / "publicar_borradores.py"

CHANGELOG = """\
# Registro de cambios

## Sin publicar

## 1.2.3 - 2026-12-10

### Agregado

- Algo nuevo.

```md
## 9.9.9 - 2026-01-01
```

## 4.5.6 - 2026-12-09

Primera versión.

## 0.0.9

Sin fecha.

## 0.0.8 - 2026-12-01

## 0.0.7 - 2026-12-01
"""


def _correr(script: Path, *argumentos: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-X", "utf8", "-I", str(script), *argumentos],
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
    )


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8", newline="")
    return tmp_path


# --- notas.py -------------------------------------------------------------------------------------------------------


def test_las_notas_son_la_seccion_sin_su_titulo(raiz: Path) -> None:
    resultado = _correr(NOTAS, "1.2.3", "--raiz", str(raiz))
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout == "### Agregado\n\n- Algo nuevo.\n\n```md\n## 9.9.9 - 2026-01-01\n```\n"


def test_las_notas_con_fin_de_linea_crlf(raiz: Path) -> None:
    (raiz / "CHANGELOG.md").write_text(CHANGELOG.replace("\n", "\r\n"), encoding="utf-8", newline="")
    resultado = _correr(NOTAS, "4.5.6", "--raiz", str(raiz))
    assert resultado.stdout == "Primera versión.\n"


@pytest.mark.parametrize("version", ["1.2.3", "4.5.6"])
def test_verificar_una_version_fechada(raiz: Path, version: str) -> None:
    resultado = _correr(NOTAS, "--verificar", version, "--raiz", str(raiz))
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout == ""


@pytest.mark.parametrize(
    ("version", "mensaje"),
    [
        ("0.0.9", "no trae la fecha: «## 0.0.9»"),
        ("0.0.8", "está vacía"),
        ("0.3.0", "no tiene la versión 0.3.0"),
        ("9.9.9", "no tiene la versión 9.9.9"),  # dentro de un bloque de código no es un título
    ],
)
def test_verificar_falla(raiz: Path, version: str, mensaje: str) -> None:
    resultado = _correr(NOTAS, "--verificar", version, "--raiz", str(raiz))
    assert resultado.returncode == 1
    assert mensaje in resultado.stderr


def test_las_notas_de_una_version_que_no_esta_fallan(raiz: Path) -> None:
    resultado = _correr(NOTAS, "0.3.0", "--raiz", str(raiz))
    assert resultado.returncode == 1
    assert resultado.stdout == ""


def test_un_changelog_que_no_esta_falla(tmp_path: Path) -> None:
    resultado = _correr(NOTAS, "4.5.6", "--raiz", str(tmp_path))
    assert resultado.returncode == 1
    assert "no se pudo leer CHANGELOG.md" in resultado.stderr


@pytest.mark.parametrize(
    "argumentos", [[], ["v4.5.6"], ["0.1"], ["4.5.6", "1.2.3"], ["4.5.6", "--raiz"], ["--verificar"]]
)
def test_notas_con_argumentos_que_no_sirven_sale_con_2(argumentos: list[str]) -> None:
    resultado = _correr(NOTAS, *argumentos)
    assert resultado.returncode == 2
    assert resultado.stderr.startswith("Uso:")


def test_el_changelog_del_repositorio_se_puede_leer() -> None:
    # Sin --raiz: el CHANGELOG de este repositorio. «Sin publicar» no es una versión X.Y.Z.
    resultado = _correr(NOTAS, "--verificar", "999.0.0")
    assert resultado.returncode == 1
    assert "no tiene la versión 999.0.0" in resultado.stderr


# --- publicar_borradores.py -----------------------------------------------------------------------------------------

SHA = "c" * 40


def _releases(*borradores: tuple[str, str, bool]) -> str:
    return json.dumps([{"tagName": t, "name": n, "isDraft": d} for t, n, d in borradores])


def _pypi(*versiones: str, vacias: tuple[str, ...] = ()) -> str:
    releases: dict[str, list[dict[str, str]]] = {v: [{"filename": f"enrolamiento-{v}.tar.gz"}] for v in versiones}
    releases.update({v: [] for v in vacias})
    return json.dumps({"info": {"name": "enrolamiento"}, "releases": releases})


def _etiquetas(*nombres: str) -> str:
    return "".join(f"{SHA}\trefs/tags/{n}\n" for n in nombres)


def _borradores(tmp_path: Path, releases: str, pypi: str | None, etiquetas: str) -> subprocess.CompletedProcess[str]:
    archivos: list[str] = []
    for nombre, contenido in (("releases.json", releases), ("pypi.json", pypi), ("etiquetas.txt", etiquetas)):
        archivo = tmp_path / nombre
        if contenido is not None:
            archivo.write_text(contenido, encoding="utf-8")
        archivos.append(str(archivo))
    return _correr(BORRADORES, *archivos)


def test_publica_el_borrador_cuya_version_esta_en_pypi_y_cuya_etiqueta_existe(tmp_path: Path) -> None:
    resultado = _borradores(
        tmp_path,
        _releases(
            ("v0.3.0", "v0.3.0", True),  # PyPI todavía no la tiene
            ("v1.2.3", "v1.2.3", True),  # se publica
            ("v4.5.6", "v4.5.6", False),  # ya publicada
            ("v0.0.9", "v0.0.9", True),  # sin etiqueta
            ("v0.0.8", "otro título", True),
            ("prueba", "prueba", True),
            ("v0.0.7", "v0.0.7", True),  # PyPI la tiene sin archivos
        ),
        _pypi("1.2.3", "4.5.6", "0.0.9", "0.0.8", vacias=("0.0.7",)),
        _etiquetas("v0.3.0", "v1.2.3", "v4.5.6", "v0.0.8", "v0.0.7", "prueba"),
    )
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout == "v1.2.3\n"
    assert "v0.3.0: queda como borrador, PyPI todavía no tiene la versión." in resultado.stderr
    assert "v1.2.3: PyPI ya tiene la versión y la etiqueta existe; se publica." in resultado.stderr
    assert "v0.0.9: queda como borrador, la etiqueta no existe en el repositorio." in resultado.stderr
    assert "v0.0.8: queda como borrador, su título no es v0.0.8." in resultado.stderr
    assert "prueba: queda como borrador, su etiqueta no es vX.Y.Z." in resultado.stderr
    assert "v0.0.7: queda como borrador, PyPI todavía no tiene la versión." in resultado.stderr
    assert "v4.5.6" not in resultado.stderr


def test_sin_borradores_no_lee_pypi(tmp_path: Path) -> None:
    resultado = _borradores(tmp_path, _releases(("v4.5.6", "v4.5.6", False)), None, "")
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout == ""
    assert resultado.stderr == "No hay borradores.\n"


def test_un_pypi_vacio_es_un_proyecto_sin_versiones(tmp_path: Path) -> None:
    resultado = _borradores(tmp_path, _releases(("v4.5.6", "v4.5.6", True)), "", _etiquetas("v4.5.6"))
    assert resultado.returncode == 0, resultado.stderr
    assert resultado.stdout == ""
    assert "PyPI todavía no tiene la versión" in resultado.stderr


def test_las_lineas_de_ls_remote_que_no_son_etiquetas_se_ignoran(tmp_path: Path) -> None:
    etiquetas = f"{SHA}\trefs/heads/v4.5.6\r\n{SHA}\trefs/tags/v4.5.6^{{}}\nbasura\n"
    resultado = _borradores(tmp_path, _releases(("v4.5.6", "v4.5.6", True)), _pypi("4.5.6"), etiquetas)
    assert resultado.stdout == ""
    assert "la etiqueta no existe" in resultado.stderr


@pytest.mark.parametrize(
    ("releases", "pypi", "mensaje"),
    [
        ("no es json", _pypi(), "no es JSON"),
        ("{}", _pypi(), "no es un arreglo"),
        (json.dumps([{"tagName": "v4.5.6", "name": "v4.5.6"}]), _pypi(), "no trae tagName, name e isDraft"),
        (json.dumps(["v4.5.6"]), _pypi(), "no trae tagName, name e isDraft"),
        (_releases(("v4.5.6", "v4.5.6", True)), "{", "no es JSON"),
        (_releases(("v4.5.6", "v4.5.6", True)), json.dumps({"info": {"name": "otro"}, "releases": {}}), "no trae"),
        (_releases(("v4.5.6", "v4.5.6", True)), json.dumps({"info": {"name": "enrolamiento"}}), "no trae"),
        (_releases(("v4.5.6", "v4.5.6", True)), json.dumps([]), "no trae el proyecto"),
    ],
)
def test_una_entrada_que_no_se_entiende_sale_con_2(tmp_path: Path, releases: str, pypi: str, mensaje: str) -> None:
    resultado = _borradores(tmp_path, releases, pypi, "")
    assert resultado.returncode == 2
    assert mensaje in resultado.stderr
    assert resultado.stdout == ""


def test_un_archivo_que_no_esta_sale_con_2(tmp_path: Path) -> None:
    resultado = _borradores(tmp_path, _releases(("v4.5.6", "v4.5.6", True)), None, "")
    assert resultado.returncode == 2
    assert "no se pudo leer" in resultado.stderr


def test_borradores_con_argumentos_de_menos_sale_con_2() -> None:
    resultado = _correr(BORRADORES, "a", "b")
    assert resultado.returncode == 2
    assert resultado.stderr.startswith("Uso:")
