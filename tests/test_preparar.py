"""`python tools/preparar.py X.Y.Z`, el paso 1 de RELEASING.md.

Corre sobre una copia en una carpeta temporal (`--raiz`), nunca sobre el repositorio. Las mismas pruebas que
`tests/PrepararTest.php` del SDK de PHP.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest

from enrolamiento import VERSION

RAIZ = Path(__file__).resolve().parent.parent
HERRAMIENTA = RAIZ / "tools" / "preparar.py"
VERSION_PY = "src/enrolamiento/_version.py"

CHANGELOG = """\
# Registro de cambios

Cabecera.

## Sin publicar

### Agregado

- Algo nuevo.

## 0.2.0 - 2026-12-09

- Lo anterior.
"""


@pytest.fixture
def raiz(tmp_path: Path) -> Path:
    """Una copia de los archivos que toca `preparar`, con la versión en 0.2.0."""
    destino = tmp_path / VERSION_PY
    destino.parent.mkdir(parents=True)
    original = (RAIZ / VERSION_PY).read_text(encoding="utf-8")
    # Las pruebas suponen que el repositorio está en esta versión: si no, la copia no sirve de punto de partida.
    copia = original.replace(f'VERSION = "{VERSION}"', 'VERSION = "0.2.0"')
    assert copia != original or VERSION == "0.2.0"
    destino.write_text(copia, encoding="utf-8", newline="")
    (tmp_path / "CHANGELOG.md").write_text(CHANGELOG, encoding="utf-8", newline="")
    return tmp_path


def correr(raiz: Path | None, *argumentos: str) -> subprocess.CompletedProcess[str]:
    comando = [sys.executable, "-X", "utf8", "-I", str(HERRAMIENTA), *argumentos]
    if raiz is not None:
        comando += ["--raiz", str(raiz)]
    return subprocess.run(comando, capture_output=True, text=True, encoding="utf-8", check=False)


def leer(raiz: Path, archivo: str) -> str:
    with (raiz / archivo).open(encoding="utf-8", newline="") as f:
        return f.read()


def contenidos(raiz: Path) -> dict[str, str]:
    return {archivo: leer(raiz, archivo) for archivo in (VERSION_PY, "CHANGELOG.md")}


def falla_sin_tocar_nada(raiz: Path, argumentos: list[str], mensaje: str) -> None:
    antes = contenidos(raiz)

    resultado = correr(raiz, *argumentos)

    assert resultado.returncode == 1, resultado.stderr
    assert resultado.stdout == ""
    assert mensaje in resultado.stderr
    assert "No se cambió ningún archivo." in resultado.stderr
    assert contenidos(raiz) == antes


def test_sube_la_version_y_fecha_el_changelog_con_una_seccion_nueva_vacia_arriba(raiz: Path) -> None:
    resultado = correr(raiz, "0.3.0", "--fecha", "2026-12-20")

    assert resultado.returncode == 0, resultado.stderr
    assert "Versión 0.3.0 preparada con fecha 2026-12-20" in resultado.stdout
    assert leer(raiz, "CHANGELOG.md") == (
        "# Registro de cambios\n\nCabecera.\n\n## Sin publicar\n\n## 0.3.0 - 2026-12-20\n\n### Agregado\n\n"
        "- Algo nuevo.\n\n## 0.2.0 - 2026-12-09\n\n- Lo anterior.\n"
    )
    version_py = leer(raiz, VERSION_PY)
    assert 'VERSION = "0.3.0"\n' in version_py
    assert "0.2.0" not in version_py


def test_sin_fecha_usa_la_de_hoy_en_utc(raiz: Path) -> None:
    antes = datetime.now(UTC).date().isoformat()
    resultado = correr(raiz, "0.2.1")
    despues = datetime.now(UTC).date().isoformat()

    assert resultado.returncode == 0, resultado.stderr
    changelog = leer(raiz, "CHANGELOG.md")
    assert f"## 0.2.1 - {antes}\n" in changelog or f"## 0.2.1 - {despues}\n" in changelog


def test_respeta_el_fin_de_linea_crlf(raiz: Path) -> None:
    (raiz / "CHANGELOG.md").write_text(CHANGELOG.replace("\n", "\r\n"), encoding="utf-8", newline="")

    resultado = correr(raiz, "0.3.0", "--fecha", "2026-12-20")

    assert resultado.returncode == 0, resultado.stderr
    changelog = leer(raiz, "CHANGELOG.md")
    assert "## Sin publicar\r\n\r\n## 0.3.0 - 2026-12-20\r\n\r\n### Agregado" in changelog
    assert "\n" not in changelog.replace("\r\n", "")


def test_un_sin_publicar_dentro_de_un_bloque_de_codigo_no_cuenta(raiz: Path) -> None:
    (raiz / "CHANGELOG.md").write_text(
        "# Registro\n\n```md\n## Sin publicar\n```\n\n## Sin publicar\n\n- Algo.\n\n"
        "## 0.2.0 - 2026-12-09\n\n- Antes.\n",
        encoding="utf-8",
        newline="",
    )

    resultado = correr(raiz, "0.3.0", "--fecha", "2026-12-20")

    assert resultado.returncode == 0, resultado.stderr
    assert leer(raiz, "CHANGELOG.md") == (
        "# Registro\n\n```md\n## Sin publicar\n```\n\n## Sin publicar\n\n## 0.3.0 - 2026-12-20\n\n- Algo.\n\n"
        "## 0.2.0 - 2026-12-09\n\n- Antes.\n"
    )


@pytest.mark.parametrize(
    "version",
    ["v0.3.0", "0.3", "0.3.0.1", "0.3.0-rc.1", "0.3.0+1", "00.3.0", "0.03.0", " 0.3.0", "0.3.0 ", "", "0.٣.0", "١.0.0"],
)
def test_rechaza_una_version_mal_formada(raiz: Path, version: str) -> None:
    falla_sin_tocar_nada(raiz, [version], "la versión tiene que ser X.Y.Z")


def test_el_mensaje_de_una_version_mal_formada_no_repite_el_valor(raiz: Path) -> None:
    resultado = correr(raiz, "1.2.3-secreto")

    assert resultado.returncode == 1
    assert "secreto" not in resultado.stderr


@pytest.mark.parametrize("version", ["0.2.0", "0.1.9", "0.1.10", "0.0.1"])
def test_rechaza_una_version_que_no_es_mayor(raiz: Path, version: str) -> None:
    falla_sin_tocar_nada(raiz, [version], f"la versión {version} no es mayor que la actual, 0.2.0")


def test_la_version_se_compara_por_numeros_no_por_texto(raiz: Path) -> None:
    resultado = correr(raiz, "0.10.0", "--fecha", "2026-12-20")

    assert resultado.returncode == 0, resultado.stderr


def test_rechaza_una_version_que_ya_esta_en_el_changelog(raiz: Path) -> None:
    changelog = CHANGELOG.replace("## 0.2.0 - 2026-12-09", "## 0.3.0 - 2026-12-09")
    (raiz / "CHANGELOG.md").write_text(changelog, encoding="utf-8", newline="")

    falla_sin_tocar_nada(raiz, ["0.3.0"], "el CHANGELOG ya tiene la versión 0.3.0")


def test_rechaza_un_changelog_sin_sin_publicar(raiz: Path) -> None:
    (raiz / "CHANGELOG.md").write_text(
        "# Registro\n\n## 0.2.0 - 2026-12-09\n\n- Lo anterior.\n", encoding="utf-8", newline=""
    )

    falla_sin_tocar_nada(raiz, ["0.3.0"], "el CHANGELOG no tiene la sección «## Sin publicar»")


def test_un_sin_publicar_solo_dentro_de_codigo_no_cuenta(raiz: Path) -> None:
    (raiz / "CHANGELOG.md").write_text(
        "# Registro\n\n~~~\n## Sin publicar\n\n- Algo.\n~~~\n\n## 0.2.0 - 2026-12-09\n\n- Antes.\n",
        encoding="utf-8",
        newline="",
    )

    falla_sin_tocar_nada(raiz, ["0.3.0"], "el CHANGELOG no tiene la sección «## Sin publicar»")


@pytest.mark.parametrize(
    "changelog",
    [
        "# Registro\n\n## Sin publicar\n\n\n## 0.2.0 - 2026-12-09\n\n- Antes.\n",
        "# Registro\n\n## Sin publicar\n \t\n",
        "# Registro\n\n## Sin publicar",
    ],
)
def test_rechaza_una_seccion_sin_publicar_vacia(raiz: Path, changelog: str) -> None:
    (raiz / "CHANGELOG.md").write_text(changelog, encoding="utf-8", newline="")

    falla_sin_tocar_nada(raiz, ["0.3.0"], "la sección «## Sin publicar» del CHANGELOG está vacía")


@pytest.mark.parametrize("fecha", ["2026-02-29", "2026-13-01", "20261220", "hoy", "2026-12-2O", "２026-12-20"])
def test_rechaza_una_fecha_que_no_existe(raiz: Path, fecha: str) -> None:
    falla_sin_tocar_nada(raiz, ["0.3.0", "--fecha", fecha], "la fecha tiene que ser AAAA-MM-DD")


def test_rechaza_un_version_py_sin_la_version(raiz: Path) -> None:
    (raiz / VERSION_PY).write_text('"""Sin versión."""\n', encoding="utf-8", newline="")

    falla_sin_tocar_nada(raiz, ["0.3.0"], "no se encontró VERSION en src/enrolamiento/_version.py")


def test_rechaza_un_version_py_con_la_version_dos_veces(raiz: Path) -> None:
    (raiz / VERSION_PY).write_text('VERSION = "0.2.0"\nVERSION = "0.2.0"\n', encoding="utf-8", newline="")

    falla_sin_tocar_nada(raiz, ["0.3.0"], "src/enrolamiento/_version.py tiene que traer una vez")


def test_sin_changelog_falla_sin_tocar_nada(raiz: Path) -> None:
    (raiz / "CHANGELOG.md").unlink()
    antes = leer(raiz, VERSION_PY)

    resultado = correr(raiz, "0.3.0")

    assert resultado.returncode == 1
    assert "no se pudo leer CHANGELOG.md." in resultado.stderr
    assert leer(raiz, VERSION_PY) == antes


@pytest.mark.parametrize(
    "argumentos",
    [[], ["0.3.0", "0.4.0"], ["0.3.0", "--fecha"], ["--otra"], ["0.3.0", "--raiz"]],
)
def test_sin_version_o_con_argumentos_de_mas_sale_con_dos(argumentos: list[str]) -> None:
    resultado = correr(None, *argumentos)

    assert resultado.returncode == 2, argumentos
    assert "Uso:" in resultado.stderr
    assert resultado.stdout == ""


def test_sobre_el_repositorio_la_version_actual_es_x_y_z() -> None:
    """Lo que `preparar` lee del repositorio real: si deja de encontrarlo, la release no se puede preparar."""
    texto = (RAIZ / VERSION_PY).read_text(encoding="utf-8")
    assert texto.count(f'VERSION = "{VERSION}"') == 1
    assert re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", VERSION, re.ASCII)


# Los archivos que pueden llevar la versión actual: los que cambia `preparar`, y los que la nombran como ejemplo.
# uv.lock no lleva la del SDK (la versión es dinámica: la entrada `enrolamiento` no tiene `version`), pero sí las de
# las herramientas, que pueden coincidir con la nuestra.
_PUEDEN_LLEVARLA = {
    "CHANGELOG.md",
    VERSION_PY,
    "tools/preparar.py",
    "tests/test_preparar.py",
    "uv.lock",
}


def test_ninguna_otra_ruta_versionada_lleva_la_version() -> None:
    """Si otro archivo empieza a llevar la versión, ARCHIVOS_CON_VERSION de tools/preparar.py tiene que nombrarlo.

    Si no, `preparar` lo dejaría atrás. La etiqueta `v0.0.0-prueba.<n>` de probar-app.yml no es la versión.
    """
    if not (RAIZ / ".git").exists() or shutil.which("git") is None:
        pytest.skip("fuera de un repositorio git (por ejemplo, desde el sdist)")
    listado = subprocess.run(["git", "-C", str(RAIZ), "ls-files", "-z"], capture_output=True, check=True).stdout.decode(
        "utf-8"
    )
    rutas = [r for r in listado.split("\0") if r]
    assert VERSION_PY in rutas
    patron = re.compile(r"(?<![0-9.])" + re.escape(VERSION) + r"(?![0-9.])(?!-prueba\.)", re.ASCII)
    extra: list[str] = []
    for ruta in rutas:
        if ruta in _PUEDEN_LLEVARLA or not (RAIZ / ruta).is_file():
            continue
        contenido = (RAIZ / ruta).read_bytes()
        if b"\0" in contenido:
            continue
        for numero, linea in enumerate(contenido.decode("utf-8", "replace").splitlines(), start=1):
            if patron.search(linea):
                extra.append(f"{ruta}:{numero}")
    assert extra == []


def test_uv_lock_no_lleva_la_version_del_sdk() -> None:
    texto = (RAIZ / "uv.lock").read_text(encoding="utf-8")
    entrada = re.search(r'\[\[package\]\]\nname = "enrolamiento"\n(.*?)(?:\n\n|\Z)', texto, re.DOTALL)
    assert entrada is not None
    assert "version =" not in entrada.group(1)
