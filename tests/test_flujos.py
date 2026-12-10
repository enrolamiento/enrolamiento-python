"""Los flujos de humo y de mutación (humo-sandbox.yml, mutation.yml) y el humo con Prism de verify.yml."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

FLUJOS = Path(__file__).resolve().parent.parent / ".github" / "workflows"
NUEVOS = ("humo-sandbox.yml", "mutation.yml")


def _leer(nombre: str) -> str:
    return (FLUJOS / nombre).read_text(encoding="utf-8")


@pytest.mark.parametrize("nombre", NUEVOS)
def test_cada_accion_va_fijada_por_sha(nombre: str) -> None:
    usos = re.findall(r"uses: (\S+)(.*)", _leer(nombre))

    assert usos
    for accion, comentario in usos:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", accion, re.ASCII), accion
        assert re.fullmatch(r" # v[0-9.]+", comentario, re.ASCII), (accion, comentario)


@pytest.mark.parametrize("nombre", NUEVOS)
def test_ningun_checkout_deja_credenciales_ni_usa_secretos(nombre: str) -> None:
    texto = _leer(nombre)

    assert texto.count("actions/checkout@") == texto.count("persist-credentials: false")
    assert "secrets." not in texto
    assert re.search(r"^permissions:\n  contents: read$", texto, re.M)


def test_mutacion_y_verify_usan_los_mismos_vectores() -> None:
    def ref(texto: str) -> str:
        refs = re.findall(r"repository: enrolamiento/sdk-conformance\n\s+ref: (.+)", texto)
        assert len(refs) == 1
        return str(refs[0])

    assert ref(_leer("mutation.yml")) == ref(_leer("verify.yml"))


def test_los_flujos_programados_corren_tambien_a_mano() -> None:
    for nombre in NUEVOS:
        texto = _leer(nombre)
        assert "schedule:" in texto
        assert "workflow_dispatch:" in texto
        assert "pull_request" not in texto
        assert "push:" not in texto


def test_el_humo_del_sandbox_falla_si_el_sandbox_falla() -> None:
    texto = _leer("humo-sandbox.yml")

    assert "continue-on-error" not in texto
    assert "|| true" not in texto
    assert "python -I tests/humo/humo.py --sandbox" in texto


def test_verify_corre_el_humo_con_prism_sobre_lo_instalado() -> None:
    texto = _leer("verify.yml")

    assert "@stoplight/prism-cli@5.14.2" in texto
    # Dentro del bucle que instala la rueda y el sdist en entornos limpios: el humo corre sobre lo instalado.
    bucle = re.search(r"for archivo in paquete/\*\.whl paquete/\*\.tar\.gz; do\n(.*?)\n\s+done", texto, re.S)
    assert bucle is not None
    assert '"$py" -I "$GITHUB_WORKSPACE/tests/humo/humo.py" --prism http://127.0.0.1:4010' in bucle.group(1)
