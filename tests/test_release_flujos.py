"""Guardas que leen los flujos de publicación: lo que no se puede ejercitar sin publicar se comprueba en el fuente.

Sin un lector de YAML (no es dependencia del repositorio): los flujos se cortan en jobs y pasos por su sangría, que
actionlint ya valida en la CI de cada cambio. Lo que se comprueba es lo que el plan pide del release y no se ve hasta
una versión real:

- el job con secretos (`release`) no baja el repositorio y es el único con `id-token: write`;
- los scripts que corre llegan en el artifact `herramientas` de `checks`, del mismo commit;
- en sus pasos `run`, las variables para pedir el token de OIDC van vacías;
- las actions, fijadas por SHA de 40 hexadecimales con su versión en un comentario, y la de la App y la de PyPI en los
  SHA acordados; todo checkout con `persist-credentials: false`;
- los jobs `checks`, `suite`, `verify` y `release`, los que exige el script de estado de los repos públicos, y la
  matriz de `suite`, la de ci.yml.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
FLUJOS = RAIZ / ".github" / "workflows"
RELEASE = FLUJOS / "release.yml"

ACCION_DE_LA_APP = "actions/create-github-app-token@f418cff399f7aef4c2f0ad47e25ca7a6abbdd6fc # v3.4.0"
PYPI = "pypa/gh-action-pypi-publish@7245906fb61fa33a13554f9d5fb856fe61758086 # v1.14.3"

# El sdist trae las pruebas pero no .github (tests/test_empaquetado.py): ahí no hay flujos que leer.
pytestmark = pytest.mark.skipif(not RELEASE.is_file(), reason="sin .github: corren desde el sdist")


def _leer(archivo: Path) -> str:
    return archivo.read_text(encoding="utf-8")


def _jobs(texto: str) -> dict[str, str]:
    """El texto de cada job de un flujo, por su nombre, en orden."""
    inicio = texto.index("\njobs:\n") + len("\njobs:\n")
    jobs: dict[str, str] = {}
    nombre: str | None = None
    for linea in texto[inicio:].splitlines(keepends=True):
        encabezado = re.fullmatch(r"  ([A-Za-z0-9_-]+):\n", linea)
        if encabezado is not None:
            clave: str = encabezado.group(1)
            nombre = clave
            jobs[clave] = ""
        elif nombre is not None:
            jobs[nombre] += linea
    return jobs


def _pasos(job: str) -> list[str]:
    """Los pasos de un job (lo que sigue a `steps:`), cada uno con sus líneas."""
    if "    steps:\n" not in job:
        return []
    cuerpo = job.split("    steps:\n", 1)[1]
    pasos = re.split(r"\n(?=      - )", cuerpo)
    return [p for p in pasos if p.startswith("      - ")]


def test_release_tiene_los_jobs_de_los_otros_sdk() -> None:
    assert list(_jobs(_leer(RELEASE))) == ["checks", "suite", "verify", "release"]


def test_el_flujo_no_pide_permisos_y_cada_job_pide_los_suyos() -> None:
    for archivo in ("release.yml", "probar-app.yml", "publicar-borradores.yml"):
        texto = _leer(FLUJOS / archivo)
        assert "\npermissions: {}\n" in texto, archivo
        for nombre, job in _jobs(texto).items():
            assert re.search(r"^    permissions:", job, re.MULTILINE), (archivo, nombre)


def test_solo_release_pide_id_token_y_no_baja_el_repositorio() -> None:
    jobs = _jobs(_leer(RELEASE))
    release = jobs["release"]
    assert "      id-token: write" in release
    assert "    environment: release\n" in release
    assert "actions/checkout" not in release
    assert "git clone" not in release
    assert "git fetch" not in release
    for nombre, job in jobs.items():
        if nombre != "release":
            assert "id-token" not in job, nombre
            assert "environment:" not in job, nombre
            assert "secrets." not in job, nombre
    assert "secrets.RELEASE_APP_PRIVATE_KEY" in release


def test_los_pasos_run_de_release_no_ven_el_token_de_oidc() -> None:
    pasos = [p for p in _pasos(_jobs(_leer(RELEASE))["release"]) if "\n        run:" in p]
    assert len(pasos) >= 6
    for paso in pasos:
        assert "          ACTIONS_ID_TOKEN_REQUEST_URL: ''\n" in paso, paso.splitlines()[0]
        assert "          ACTIONS_ID_TOKEN_REQUEST_TOKEN: ''\n" in paso, paso.splitlines()[0]


def test_release_corre_solo_los_scripts_que_sube_checks() -> None:
    jobs = _jobs(_leer(RELEASE))
    subidos = set(re.findall(r"^            tools/release/([a-z_]+\.py)$", jobs["checks"], re.MULTILINE))
    usados = set(re.findall(r"\$RUNNER_TEMP/herramientas/([a-z_]+\.py)", jobs["release"] + jobs["verify"]))
    assert usados == {"paquete_publicado.py", "etiqueta.py"}
    assert usados <= subidos
    for script in subidos:
        assert (RAIZ / "tools" / "release" / script).is_file()
    # Ningún otro código del repositorio: python3 corre solo esos scripts (o un -c de una línea).
    for linea in jobs["release"].splitlines():
        if "python3 " in linea and "python3 -I -c" not in linea:
            assert "$RUNNER_TEMP/herramientas/" in linea, linea


def test_release_publica_con_la_accion_de_pypi_y_atestaciones() -> None:
    jobs = _jobs(_leer(RELEASE))
    publicar = [p for p in _pasos(jobs["release"]) if "gh-action-pypi-publish" in p]
    assert len(publicar) == 1
    paso = publicar[0]
    assert f"uses: {PYPI}\n" in paso
    assert "          attestations: true\n" in paso
    assert "          packages-dir: dist/\n" in paso
    assert "skip-existing: ${{ steps.pypi.outputs.estado == 'incompleta' }}" in paso
    assert "if: steps.pypi.outputs.estado == 'ausente' || steps.pypi.outputs.estado == 'incompleta'" in paso
    assert all("gh-action-pypi-publish" not in j for n, j in jobs.items() if n != "release")


def test_release_publica_antes_de_etiquetar_y_compara_con_pypi_antes_de_publicar() -> None:
    nombres = [re.search(r"name: (.+)", p) for p in _pasos(_jobs(_leer(RELEASE))["release"])]
    orden = [n.group(1) for n in nombres if n is not None]
    for anterior, siguiente in [
        ("Installation token of the tag App", "What PyPI has of the version"),
        ("The package is the one verify checked", "What PyPI has of the version"),
        ("What PyPI has of the version", "Publish to PyPI"),
        ("Publish to PyPI", "Create the annotated tag"),
        ("Create the annotated tag", "Create the draft release"),
    ]:
        assert orden.index(anterior) < orden.index(siguiente), (anterior, siguiente)


def test_actions_fijadas_por_sha_con_su_version() -> None:
    for archivo in sorted(FLUJOS.glob("*.yml")):
        for uso in re.findall(r"uses: (.+)", _leer(archivo)):
            if uso.startswith("./.github/workflows/"):
                continue
            assert re.fullmatch(r"[\w.-]+/[\w./-]+@[0-9a-f]{40} # v[0-9]+(\.[0-9]+)*", uso), (archivo.name, uso)


def test_el_token_de_la_app_con_la_misma_accion_en_release_y_probar_app() -> None:
    for archivo in ("release.yml", "probar-app.yml"):
        texto = _leer(FLUJOS / archivo)
        assert f"uses: {ACCION_DE_LA_APP}\n" in texto, archivo
        assert "client-id: ${{ vars.RELEASE_APP_CLIENT_ID }}" in texto
        assert "private-key: ${{ secrets.RELEASE_APP_PRIVATE_KEY }}" in texto
        assert "repositories: ${{ github.event.repository.name }}" in texto
        assert "permission-contents: write" in texto


@pytest.mark.parametrize("archivo", ["release.yml", "probar-app.yml", "publicar-borradores.yml", "verify.yml"])
def test_todo_checkout_sin_credenciales(archivo: str) -> None:
    pasos = [p for job in _jobs(_leer(FLUJOS / archivo)).values() for p in _pasos(job)]
    checkouts = [p for p in pasos if "actions/checkout@" in p]
    assert checkouts or archivo == "release.yml"
    for paso in checkouts:
        assert "persist-credentials: false" in paso, paso


def test_probar_app_borra_solo_etiquetas_de_prueba() -> None:
    texto = _leer(FLUJOS / "probar-app.yml")
    assert "ETIQUETA: v0.0.0-prueba.${{ github.run_id }}" in texto
    assert "if: always() && steps.app.outputs.token != ''" in texto
    assert 'python3 -I tools/release/etiqueta.py borrar "$ETIQUETA"' in texto
    assert "    environment: release\n" in texto


def test_la_matriz_de_suite_es_la_de_la_ci() -> None:
    ci = _leer(FLUJOS / "ci.yml")
    jobs_ci = _jobs(ci)

    def versiones(job: str) -> list[str]:
        encontrado = re.search(r"python: \[([^\]]*)\]", job)
        assert encontrado is not None
        return re.findall(r"'([0-9.]+)'", encontrado.group(1))

    esperadas = {(v, "ubuntu-latest") for v in versiones(jobs_ci["linux"])}
    esperadas |= {(v, "windows-latest") for v in versiones(jobs_ci["windows"])}
    celdas = re.findall(
        r"- \{ python: '([0-9.]+)', sistema: ([a-z-]+), completa: (true|false) \}", _jobs(_leer(RELEASE))["suite"]
    )
    assert {(v, s) for v, s, _ in celdas} == esperadas
    assert len(celdas) == len(esperadas)
    # Una sola celda completa, la que arma el paquete: la misma que en la CI.
    assert [(v, s) for v, s, c in celdas if c == "true"] == [("3.11", "ubuntu-latest")]
    assert "completa: ${{ matrix.python == '3.11' }}" in jobs_ci["linux"]
