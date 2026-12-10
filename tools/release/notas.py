"""Las notas de una versión, de su sección del CHANGELOG, y si esa sección está lista para publicarse.

Uso:
    python -I tools/release/notas.py [--verificar] <X.Y.Z> [--raiz <carpeta>]

Sin --verificar escribe en stdout la sección `## X.Y.Z - …` de CHANGELOG.md, sin su título: el texto del GitHub
Release. Con --verificar no escribe nada y sale con 1 si el CHANGELOG no tiene la versión, si su título no es
`## X.Y.Z - AAAA-MM-DD` (una versión que todavía dice «Sin publicar», o sin fecha, no se publica) o si la sección está
vacía. Sale con 2 si los argumentos no sirven. Con --raiz lee el CHANGELOG de otra carpeta (las pruebas).

Lo corre el job `checks` de release.yml, con el repositorio bajado. Lee las secciones con las mismas funciones que
`tools/preparar.py` (que se carga de su archivo: con `python -I`, la carpeta del script no está en sys.path), así las
dos herramientas no pueden leer distinto el CHANGELOG. Sin dependencias.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

USO = "Uso: python -I tools/release/notas.py [--verificar] <X.Y.Z> [--raiz <carpeta>]"
_SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", re.ASCII)
_TITULO_FECHADO = re.compile(r"## \S+ - [0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)


class ErrorDeNotas(Exception):
    """La sección de la versión no está lista para publicarse; el mensaje dice por qué."""


def _preparar() -> ModuleType:
    ruta = Path(__file__).resolve().parent.parent / "preparar.py"
    spec = importlib.util.spec_from_file_location("_preparar_de_notas", ruta)
    if spec is None or spec.loader is None:
        msg = f"no se pudo cargar {ruta}"
        raise ImportError(msg)
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


_PREPARAR = _preparar()


def notas(changelog: str, version: str) -> str:
    """La sección de la versión sin su título ni líneas en blanco en los bordes; vacía si no está."""
    return str(_PREPARAR.notas_de_version(changelog, version))


def verificar(changelog: str, version: str) -> None:
    """Lanza ErrorDeNotas si la versión no tiene un título fechado y una sección con texto."""
    lista: list[str] = list(_PREPARAR.lineas(changelog))
    indice: int | None = _PREPARAR.indice_del_titulo(lista, version)
    if indice is None:
        msg = f"el CHANGELOG no tiene la versión {version}."
        raise ErrorDeNotas(msg)
    titulo = lista[indice].rstrip(" \t")
    if not _TITULO_FECHADO.fullmatch(titulo):
        msg = f"el título de la versión {version} en el CHANGELOG no trae la fecha: «{titulo}»."
        raise ErrorDeNotas(msg)
    if not notas(changelog, version):
        msg = f"la sección de la versión {version} en el CHANGELOG está vacía."
        raise ErrorDeNotas(msg)


def principal(argumentos: list[str]) -> int:
    resto = list(argumentos)
    comprobar = "--verificar" in resto
    if comprobar:
        resto.remove("--verificar")
    raiz = Path(__file__).resolve().parent.parent.parent
    if "--raiz" in resto:
        i = resto.index("--raiz")
        if i + 1 >= len(resto):
            print(USO, file=sys.stderr)
            return 2
        raiz = Path(resto[i + 1])
        del resto[i : i + 2]
    if len(resto) != 1 or not _SEMVER.fullmatch(resto[0]):
        print(USO, file=sys.stderr)
        return 2
    version = resto[0]
    error: str | None = None
    texto = ""
    try:
        with (raiz / "CHANGELOG.md").open(encoding="utf-8", newline="") as f:
            changelog = f.read()
        if comprobar:
            verificar(changelog, version)
        else:
            texto = notas(changelog, version)
    except (OSError, UnicodeDecodeError):
        error = "no se pudo leer CHANGELOG.md."
    except ErrorDeNotas as e:
        error = str(e)
    if error is not None:
        print(f"notas: {error}", file=sys.stderr)
        return 1
    if comprobar:
        print(f"El CHANGELOG tiene la versión {version} con su fecha.", file=sys.stderr)
    elif not texto:
        print(f"notas: el CHANGELOG no tiene la versión {version}.", file=sys.stderr)
        return 1
    else:
        print(texto)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
