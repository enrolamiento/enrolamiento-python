"""El paquete: lo que declara pyproject.toml y, con ENROLAMIENTO_DIST, el wheel y el sdist armados.

verify.yml arma el wheel y el sdist con `uv build` y corre este archivo con ENROLAMIENTO_DIST apuntando a la carpeta.
Sin la variable, las pruebas del wheel y el sdist se saltean: necesitan un build.
"""

from __future__ import annotations

import email.parser
import os
import re
import tarfile
import tomllib
import zipfile
from pathlib import Path
from typing import Any

import pytest

import enrolamiento

RAIZ = Path(__file__).resolve().parent.parent
PYTHON_SOPORTADOS = ["3.11", "3.12", "3.13", "3.14", "3.15"]


def _pyproject() -> dict[str, Any]:
    with (RAIZ / "pyproject.toml").open("rb") as f:
        return tomllib.load(f)


def test_la_version_sale_de_version_py_y_nada_mas() -> None:
    proyecto = _pyproject()
    assert "version" not in proyecto["project"]
    assert proyecto["project"]["dynamic"] == ["version"]
    assert proyecto["tool"]["hatch"]["version"] == {"path": "src/enrolamiento/_version.py"}
    from enrolamiento._version import VERSION  # noqa: PLC0415

    assert enrolamiento.VERSION == VERSION
    assert "VERSION" in enrolamiento.__all__


def test_sin_dependencias_de_runtime_y_con_licencia_mit() -> None:
    proyecto = _pyproject()["project"]
    assert proyecto["dependencies"] == []
    assert "optional-dependencies" not in proyecto
    assert proyecto["license"] == "MIT"
    assert proyecto["license-files"] == ["LICENSE"]
    assert (RAIZ / "LICENSE").read_text(encoding="utf-8").startswith("MIT License\n\nCopyright (c) 2026 Enrolamiento\n")
    # PEP 639: con la expresión SPDX no va un clasificador de licencia.
    assert not [c for c in proyecto["classifiers"] if c.startswith("License ::")]


def test_los_clasificadores_nombran_las_versiones_de_python_de_la_ci() -> None:
    proyecto = _pyproject()["project"]
    assert proyecto["requires-python"] == f">={PYTHON_SOPORTADOS[0]}"
    versiones = [
        c.removeprefix("Programming Language :: Python :: ")
        for c in proyecto["classifiers"]
        if re.fullmatch(r"Programming Language :: Python :: 3\.[0-9]+", c, re.ASCII)
    ]
    assert versiones == PYTHON_SOPORTADOS
    assert "Typing :: Typed" in proyecto["classifiers"]
    ci = (RAIZ / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    linux = re.search(r"^ +python: \[([^\]]*)\]", ci, re.MULTILINE | re.ASCII)
    assert linux is not None
    assert [v.strip(" '\"") for v in linux.group(1).split(",")] == PYTHON_SOPORTADOS


def test_py_typed_esta_en_el_paquete() -> None:
    assert (RAIZ / "src" / "enrolamiento" / "py.typed").is_file()


# --- El wheel y el sdist armados (ENROLAMIENTO_DIST) -----------------------------------------------------------------


@pytest.fixture
def dist() -> Path:
    carpeta = os.environ.get("ENROLAMIENTO_DIST")
    if not carpeta:
        pytest.skip("sin ENROLAMIENTO_DIST: el wheel y el sdist se prueban en verify.yml, después de `uv build`")
    return Path(carpeta)


def _unico(carpeta: Path, patron: str) -> Path:
    encontrados = sorted(carpeta.glob(patron))
    assert len(encontrados) == 1, encontrados
    return encontrados[0]


def test_el_wheel_trae_el_paquete_tipado_la_licencia_y_nada_mas(dist: Path) -> None:
    version = enrolamiento.VERSION
    wheel = _unico(dist, "*.whl")
    assert wheel.name == f"enrolamiento-{version}-py3-none-any.whl"
    info = f"enrolamiento-{version}.dist-info"
    with zipfile.ZipFile(wheel) as z:
        nombres = z.namelist()
        metadata = email.parser.Parser().parsestr(z.read(f"{info}/METADATA").decode("utf-8"))
    assert "enrolamiento/py.typed" in nombres
    assert "enrolamiento/__init__.py" in nombres
    assert f"{info}/licenses/LICENSE" in nombres
    ajenos = [n for n in nombres if not n.startswith(("enrolamiento/", f"{info}/"))]
    assert ajenos == []
    assert not [n for n in nombres if "__pycache__" in n or n.endswith(".pyc")]
    assert metadata["Name"] == "enrolamiento"
    assert metadata["Version"] == version
    assert metadata["License-Expression"] == "MIT"
    assert metadata["Requires-Python"] == ">=3.11"
    assert metadata.get_all("Requires-Dist") is None


def test_el_sdist_trae_lo_necesario_y_no_la_ci_ni_los_vectores(dist: Path) -> None:
    version = enrolamiento.VERSION
    sdist = _unico(dist, "*.tar.gz")
    assert sdist.name == f"enrolamiento-{version}.tar.gz"
    prefijo = f"enrolamiento-{version}/"
    with tarfile.open(sdist) as t:
        nombres = [m.name for m in t.getmembers()]
    assert all(n.startswith(prefijo) for n in nombres)
    relativos = {n.removeprefix(prefijo) for n in nombres}
    necesarios = {"pyproject.toml", "LICENSE", "README.md", "CHANGELOG.md", "PKG-INFO", "src/enrolamiento/py.typed"}
    assert necesarios <= relativos
    prohibidos = (".github/", "sdk-conformance/", ".git/", "dist/", ".venv/")
    assert not [n for n in relativos if n.startswith(prohibidos)]
