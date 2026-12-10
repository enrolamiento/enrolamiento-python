"""Prepara una versión (RELEASING.md, paso 1), sin commitear.

Uso:
    python tools/preparar.py X.Y.Z [--fecha AAAA-MM-DD] [--raiz <carpeta>]

Pone la versión en `src/enrolamiento/_version.py`, el único archivo que la lleva (`tests/test_preparar.py` comprueba
que ningún otro empiece a llevarla), y en CHANGELOG.md cambia el título `## Sin publicar` por `## X.Y.Z - <fecha>`,
con una sección `## Sin publicar` nueva y vacía arriba. La fecha es la de hoy en UTC, salvo con --fecha. Respeta el
fin de línea del CHANGELOG.

Sale con 1 sin tocar nada si la versión no es X.Y.Z (sin la v ni sufijos) o no es mayor que la actual, si el
CHANGELOG ya tiene la versión, no tiene `## Sin publicar` o esa sección está vacía, o si `_version.py` no trae la
versión actual donde se la espera; con 2 si los argumentos no sirven. Con --raiz trabaja sobre otra copia del
repositorio (las pruebas). Una línea `## ` dentro de un bloque de código (entre cercas ``` o ~~~) no es un título.

Hace lo mismo que `php tools/release-notes.php preparar` del SDK de PHP. Sin dependencias: corre con cualquier
Python 3.11 o más nuevo, sin instalar nada.
"""

from __future__ import annotations

import re
import sys
from datetime import UTC, date, datetime
from pathlib import Path

USO = "Uso: python tools/preparar.py <X.Y.Z> [--fecha AAAA-MM-DD] [--raiz <carpeta>]"

# Los archivos que llevan la versión del SDK, relativos a la raíz, y dónde: la versión va en el lugar de `{}`, y el
# patrón aparece una sola vez en su archivo.
ARCHIVOS_CON_VERSION: dict[str, str] = {
    "src/enrolamiento/_version.py": 'VERSION = "{}"',
}

_SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", re.ASCII)
_FECHA = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)
_VERSION_ACTUAL = re.compile(r'^VERSION = "([^"\r\n]*)"$', re.ASCII | re.MULTILINE)
_FIN_DE_LINEA = re.compile(r"\r\n|\n|\r")
_CERCA_QUE_ABRE = re.compile(r"[ \t]*(`{3,}|~{3,})", re.ASCII)
_CERCA_QUE_CIERRA = re.compile(r"[ \t]*(`{3,}|~{3,})[ \t]*", re.ASCII)


class ErrorAlPreparar(Exception):
    """Algo impide preparar la versión; el mensaje dice qué."""


def lineas(texto: str) -> list[str]:
    return _FIN_DE_LINEA.split(texto)


def dentro_de_codigo(lista: list[str]) -> list[bool]:
    """Para cada línea, si está dentro de un bloque de código cercado (las cercas incluidas).

    Una cerca abre con tres o más ``` o ~~~ y cierra con una línea de solo el mismo carácter, al menos tantas veces;
    un bloque sin cerrar llega al final.
    """
    marcas: list[bool] = []
    cerca: str | None = None
    for linea in lista:
        if cerca is None:
            abre = _CERCA_QUE_ABRE.match(linea)
            if abre is not None:
                cerca = abre.group(1)
            marcas.append(cerca is not None)
            continue
        marcas.append(True)
        cierra = _CERCA_QUE_CIERRA.fullmatch(linea)
        if cierra is not None and cierra.group(1)[0] == cerca[0] and len(cierra.group(1)) >= len(cerca):
            cerca = None
    return marcas


def indice_del_titulo(lista: list[str], version: str) -> int | None:
    """El índice de la línea `## <version>` (sola o seguida de un espacio), o None si no está."""
    titulo = f"## {version}"
    for i, (linea, en_codigo) in enumerate(zip(lista, dentro_de_codigo(lista), strict=True)):
        if not en_codigo and (linea == titulo or linea.startswith(f"{titulo} ")):
            return i
    return None


def notas_de_version(changelog: str, version: str) -> str:
    """La sección `## <version> …`, sin su título ni líneas en blanco al principio y al final; vacía si no está."""
    lista = lineas(changelog)
    inicio = indice_del_titulo(lista, version)
    if inicio is None:
        return ""
    en_codigo = dentro_de_codigo(lista)
    fin = len(lista)
    for i in range(inicio + 1, len(lista)):
        if not en_codigo[i] and lista[i].startswith("## "):
            fin = i
            break
    seccion = lista[inicio + 1 : fin]
    while seccion and not seccion[0].strip(" \t"):
        seccion.pop(0)
    while seccion and not seccion[-1].strip(" \t"):
        seccion.pop()
    return "\n".join(seccion)


def changelog_preparado(changelog: str, version: str, fecha: str) -> str:
    lista = lineas(changelog)
    if indice_del_titulo(lista, version) is not None:
        msg = f"el CHANGELOG ya tiene la versión {version}."
        raise ErrorAlPreparar(msg)
    indice = next(
        (
            i
            for i, (linea, en_codigo) in enumerate(zip(lista, dentro_de_codigo(lista), strict=True))
            if not en_codigo and linea.rstrip(" \t") == "## Sin publicar"
        ),
        None,
    )
    if indice is None:
        msg = "el CHANGELOG no tiene la sección «## Sin publicar»."
        raise ErrorAlPreparar(msg)
    if not notas_de_version(changelog, "Sin publicar"):
        msg = "la sección «## Sin publicar» del CHANGELOG está vacía: escriba qué cambia en la versión."
        raise ErrorAlPreparar(msg)
    lista[indice : indice + 1] = ["## Sin publicar", "", f"## {version} - {fecha}"]
    fin = "\r\n" if "\r\n" in changelog else "\n"
    return fin.join(lista)


def _como_tupla(version: str) -> tuple[int, int, int]:
    partes = _SEMVER.fullmatch(version)
    if partes is None:
        # Sin repetir el valor: puede ser cualquier cosa.
        msg = "la versión tiene que ser X.Y.Z (por ejemplo 0.3.0), sin la v ni sufijos."
        raise ErrorAlPreparar(msg)
    # Dígitos ASCII validados por la expresión: int() no ve nada más.
    return int(partes.group(1)), int(partes.group(2)), int(partes.group(3))


def _leer(raiz: Path, archivo: str) -> str:
    try:
        with (raiz / archivo).open(encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        pass
    msg = f"no se pudo leer {archivo}."
    raise ErrorAlPreparar(msg)


def preparar(raiz: Path, version: str, fecha: str) -> dict[str, str]:
    """Lo que cambia, sin escribirlo: el contenido nuevo de cada archivo, por su ruta relativa a la raíz."""
    nueva = _como_tupla(version)
    if _FECHA.fullmatch(fecha) is None or not _existe(fecha):
        msg = "la fecha tiene que ser AAAA-MM-DD y existir."
        raise ErrorAlPreparar(msg)

    encontrada = _VERSION_ACTUAL.search(_leer(raiz, "src/enrolamiento/_version.py"))
    if encontrada is None:
        msg = "no se encontró VERSION en src/enrolamiento/_version.py."
        raise ErrorAlPreparar(msg)
    actual = encontrada.group(1)
    if _SEMVER.fullmatch(actual) is None:
        msg = f"la versión actual de src/enrolamiento/_version.py no es X.Y.Z: «{actual}»."
        raise ErrorAlPreparar(msg)
    if nueva <= _como_tupla(actual):
        msg = f"la versión {version} no es mayor que la actual, {actual}."
        raise ErrorAlPreparar(msg)

    cambios: dict[str, str] = {}
    for archivo, patron in ARCHIVOS_CON_VERSION.items():
        texto = _leer(raiz, archivo)
        antes = patron.format(actual)
        veces = texto.count(antes)
        if veces != 1:
            msg = (
                f"{archivo} tiene que traer una vez «{antes}», y lo trae {veces}: "
                "corrija el archivo o ARCHIVOS_CON_VERSION."
            )
            raise ErrorAlPreparar(msg)
        cambios[archivo] = texto.replace(antes, patron.format(version))
    cambios["CHANGELOG.md"] = changelog_preparado(_leer(raiz, "CHANGELOG.md"), version, fecha)
    return cambios


def _existe(fecha: str) -> bool:
    try:
        date.fromisoformat(fecha)
    except ValueError:
        return False
    return True


def principal(argumentos: list[str]) -> int:
    version: str | None = None
    fecha = datetime.now(UTC).date().isoformat()
    raiz = Path(__file__).resolve().parent.parent
    i = 0
    valido = True
    while i < len(argumentos):
        argumento = argumentos[i]
        valor = argumentos[i + 1] if i + 1 < len(argumentos) else "--"
        if argumento in {"--fecha", "--raiz"} and not valor.startswith("--"):
            i += 1
            if argumento == "--fecha":
                fecha = valor
            else:
                raiz = Path(valor)
        elif version is None and not argumento.startswith("--"):
            version = argumento
        else:
            valido = False
            break
        i += 1
    if version is None or not valido:
        print(USO, file=sys.stderr)
        return 2

    error: str | None = None
    cambios: dict[str, str] = {}
    try:
        cambios = preparar(raiz, version, fecha)
    except ErrorAlPreparar as e:
        error = str(e)
    if error is not None:
        print(f"preparar: {error} No se cambió ningún archivo.", file=sys.stderr)
        return 1

    # Primero se arman todos los archivos y después se escriben: un error no deja la versión a medio subir.
    for archivo, contenido in cambios.items():
        try:
            with (raiz / archivo).open("w", encoding="utf-8", newline="") as f:
                f.write(contenido)
        except OSError:
            print(f"preparar: no se pudo escribir {archivo}.", file=sys.stderr)
            return 2
    print(f"Versión {version} preparada con fecha {fecha}: {', '.join(cambios)}.")
    print("Revise el diff (git diff), commitéelo y llévelo a main (RELEASING.md).")
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
