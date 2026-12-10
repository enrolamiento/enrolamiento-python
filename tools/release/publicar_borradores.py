"""Qué borradores de GitHub Release se pueden publicar: los de una versión que PyPI ya tiene y cuya etiqueta existe.

Uso:
    python -I tools/release/publicar_borradores.py <releases.json> <pypi.json> <etiquetas.txt>

Lo usa el flujo `Publish drafts` (publicar-borradores.yml), que baja los tres datos y publica lo que este script
escribe; el script no usa la red ni cambia nada.

- releases.json: la salida de `gh release list --json tagName,name,isDraft`.
- pypi.json: el documento del proyecto, https://pypi.org/pypi/enrolamiento/json. `releases` trae cada versión con sus
  archivos. Vacío (0 bytes): PyPI contestó 404, todavía no hay ninguna versión.
- etiquetas.txt: la salida de `git ls-remote --tags --refs origin` (`<sha>\\trefs/tags/<etiqueta>` por línea).

Escribe en stdout la etiqueta de cada borrador que se puede publicar, una por línea, y en stderr por qué deja cada uno
de los demás. Un borrador se publica solo si su etiqueta es `vX.Y.Z`, su título es el mismo `vX.Y.Z` (los que crea
release.yml), PyPI tiene la versión `X.Y.Z` con al menos un archivo y la etiqueta existe en el repositorio. Sale con 0
aunque no haya nada que publicar, y con 2 si faltan argumentos o un archivo no se puede leer o no tiene la forma
esperada. Es el `scripts/publicar-borradores.mjs` del SDK de Node, con PyPI en vez de npm.

Sin dependencias, solo la biblioteca estándar.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from typing import cast

PROYECTO = "enrolamiento"
_VERSION = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", re.ASCII)
_LINEA_DE_ETIQUETA = re.compile(r"[0-9a-f]{40,64}\trefs/tags/([^\s^]+)", re.ASCII)
_FIN_DE_LINEA = re.compile(r"\r\n|\n|\r")

USO = "Uso: python -I tools/release/publicar_borradores.py <releases.json> <pypi.json> <etiquetas.txt>"


class ErrorDeEntrada(Exception):
    """Un archivo de entrada no tiene la forma esperada."""


def _json(texto: str, que: str) -> object:
    try:
        return cast("object", json.loads(texto))
    except ValueError:
        pass
    msg = f"{que} no es JSON."
    raise ErrorDeEntrada(msg)


def _borradores(texto: str) -> list[tuple[str, str]]:
    """Los borradores, como pares (etiqueta, título), en el orden del archivo."""
    lista = _json(texto, "la lista de releases")
    if not isinstance(lista, list):
        msg = "la lista de releases no es un arreglo JSON."
        raise ErrorDeEntrada(msg)
    borradores: list[tuple[str, str]] = []
    for elemento in cast("list[object]", lista):
        release = cast("dict[str, object]", elemento) if isinstance(elemento, dict) else {}
        etiqueta, titulo, borrador = release.get("tagName"), release.get("name"), release.get("isDraft")
        if not isinstance(etiqueta, str) or not isinstance(titulo, str) or not isinstance(borrador, bool):
            msg = "un release de la lista no trae tagName, name e isDraft."
            raise ErrorDeEntrada(msg)
        if borrador:
            borradores.append((etiqueta, titulo))
    return borradores


def _versiones_en_pypi(texto: str) -> set[str]:
    """Las versiones con al menos un archivo en PyPI. Un texto vacío es un proyecto que PyPI no tiene (404)."""
    if not texto:
        return set()
    documento = _json(texto, "la respuesta de PyPI")
    raiz = cast("dict[str, object]", documento) if isinstance(documento, dict) else {}
    info = raiz.get("info")
    nombre = cast("dict[str, object]", info).get("name") if isinstance(info, dict) else None
    versiones = raiz.get("releases")
    if not isinstance(nombre, str) or nombre.lower() != PROYECTO or not isinstance(versiones, dict):
        msg = f"la respuesta de PyPI no trae el proyecto {PROYECTO}."
        raise ErrorDeEntrada(msg)
    return {
        version
        for version, archivos in cast("dict[str, object]", versiones).items()
        if isinstance(archivos, list) and archivos
    }


def _etiquetas(texto: str) -> set[str]:
    etiquetas: set[str] = set()
    for linea in _FIN_DE_LINEA.split(texto):
        coincidencia = _LINEA_DE_ETIQUETA.fullmatch(linea)
        if coincidencia is not None:
            etiquetas.add(coincidencia.group(1))
    return etiquetas


def _motivo_para_dejarlo(etiqueta: str, titulo: str, versiones: set[str], etiquetas: set[str]) -> str | None:
    if not _VERSION.fullmatch(etiqueta):
        return "su etiqueta no es vX.Y.Z"
    if titulo != etiqueta:
        return f"su título no es {etiqueta}"
    if etiqueta[1:] not in versiones:
        return "PyPI todavía no tiene la versión"
    if etiqueta not in etiquetas:
        return "la etiqueta no existe en el repositorio"
    return None


def borradores_para_publicar(releases: str, pypi: Callable[[], str], etiquetas: str) -> tuple[list[str], list[str]]:
    """(etiquetas que se publican, mensajes para stderr). `pypi` se lee solo si hay borradores."""
    borradores = _borradores(releases)
    if not borradores:
        return [], ["No hay borradores."]
    versiones = _versiones_en_pypi(pypi())
    existentes = _etiquetas(etiquetas)
    publicar: list[str] = []
    mensajes: list[str] = []
    for etiqueta, titulo in borradores:
        motivo = _motivo_para_dejarlo(etiqueta, titulo, versiones, existentes)
        if motivo is None:
            publicar.append(etiqueta)
            mensajes.append(f"{etiqueta}: PyPI ya tiene la versión y la etiqueta existe; se publica.")
        else:
            mensajes.append(f"{etiqueta}: queda como borrador, {motivo}.")
    return publicar, mensajes


def _leer(archivo: str) -> str:
    try:
        return Path(archivo).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        pass
    msg = f"no se pudo leer {archivo}."
    raise ErrorDeEntrada(msg)


def principal(argumentos: list[str]) -> int:
    if len(argumentos) != 3:
        print(USO, file=sys.stderr)
        return 2
    releases, pypi, etiquetas = argumentos
    error: str | None = None
    publicar: list[str] = []
    mensajes: list[str] = []
    try:
        publicar, mensajes = borradores_para_publicar(_leer(releases), lambda: _leer(pypi), _leer(etiquetas))
    except ErrorDeEntrada as e:
        error = str(e)
    if error is not None:
        print(f"publicar_borradores: {error}", file=sys.stderr)
        return 2
    for mensaje in mensajes:
        print(mensaje, file=sys.stderr)
    for etiqueta in publicar:
        print(etiqueta)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
