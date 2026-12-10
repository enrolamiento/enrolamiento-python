"""Crea, comprueba y borra etiquetas por la API de GitHub, con el token de instalación de la App de etiquetas.

Uso:
    python -I tools/release/etiqueta.py crear <etiqueta> <commit> <mensaje>
    python -I tools/release/etiqueta.py existe <etiqueta> <commit>
    python -I tools/release/etiqueta.py borrar <etiqueta>

Lo usan el job `release` de release.yml (crea `vX.Y.Z`) y probar-app.yml (crea, comprueba y borra
`v0.0.0-prueba.<corrida>`): los dos recorren el mismo código. Es el `scripts/etiqueta-de-version.mjs` del SDK de Node.

Lee GH_TOKEN (el token), GITHUB_REPOSITORY (`dueño/repositorio`) y, si está, GITHUB_API_URL. Escribe en stderr lo que
hizo y sale con 0 si quedó como se pidió, con 1 si no (el motivo en stderr) y con 2 si faltan argumentos o variables.

- `crear`: una etiqueta anotada (primero el objeto de la etiqueta, después la referencia). Crear la referencia nunca
  reemplaza una que existe (la API contesta 422): si ya existe y apunta a `commit`, la deja y sale con 0, así volver a
  correr el job después de etiquetar sigue; si apunta a otro commit, falla y no la toca.
- `existe`: sale con 0 solo si la etiqueta existe y apunta a `commit`.
- `borrar`: solo borra etiquetas de prueba, `v0.0.0-prueba.<número>`; cualquier otra la rechaza sin llamar a la API.
  Si ya no existe, no hay nada que borrar y sale con 0.

Cada llamada se reintenta ante errores de red, 429 y 5xx: una respuesta que se perdió después de crear la referencia
se ve en el reintento como el 422 de una etiqueta que ya existe sobre el mismo commit, y sigue. Sin dependencias, solo
la biblioteca estándar: `release` lo corre sin instalar nada y sin bajar el repositorio.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from typing import cast

PRUEBA = re.compile(r"v0\.0\.0-prueba\.[1-9][0-9]*", re.ASCII)
_NOMBRE = re.compile(r"v[0-9A-Za-z.-]+", re.ASCII)
_COMMIT = re.compile(r"[0-9a-f]{40}", re.ASCII)
_REPOSITORIO = re.compile(r"[^/\s]+/[^/\s]+", re.ASCII)

USO = (
    "Uso: python -I tools/release/etiqueta.py crear <etiqueta> <commit> <mensaje>\n"
    "     python -I tools/release/etiqueta.py existe <etiqueta> <commit>\n"
    "     python -I tools/release/etiqueta.py borrar <etiqueta>\n"
    "Con GH_TOKEN y GITHUB_REPOSITORY (dueño/repositorio) en el entorno."
)

# (método, URL, cabeceras, cuerpo) -> (status, cuerpo). Lanza OSError si la red falla.
Pedir = Callable[[str, str, Mapping[str, str], bytes | None], tuple[int, bytes]]
Esperar = Callable[[float], None]
Registrar = Callable[[str], None]


class ErrorDeEtiqueta(Exception):
    """La etiqueta no quedó como se pidió: existe sobre otro commit, la API la rechazó o no se puede borrar."""


def _pedir_por_urllib(metodo: str, url: str, cabeceras: Mapping[str, str], cuerpo: bytes | None) -> tuple[int, bytes]:
    if not url.startswith("https://"):
        msg = "solo https"
        raise OSError(msg)
    pedido = urllib.request.Request(url, data=cuerpo, headers=dict(cabeceras), method=metodo)  # noqa: S310
    try:
        with urllib.request.urlopen(pedido, timeout=30) as respuesta:  # noqa: S310 (https, comprobado arriba)
            return int(respuesta.status), respuesta.read()
    except urllib.error.HTTPError as e:
        status, leido = e.code, e.read()
    return status, leido


def _registrar_en_stderr(linea: str) -> None:
    print(linea, file=sys.stderr)


class Api:
    """La API de git del repositorio, con reintentos ante errores de red, 429 y 5xx."""

    def __init__(
        self,
        token: str,
        repositorio: str,
        *,
        url: str = "https://api.github.com",
        pedir: Pedir = _pedir_por_urllib,
        esperar: Esperar = time.sleep,
        registrar: Registrar = _registrar_en_stderr,
        intentos: int = 5,
    ) -> None:
        self.token = token
        self.repositorio = repositorio
        self.url = url.rstrip("/")
        self.pedir = pedir
        self.esperar = esperar
        self.registrar = registrar
        self.intentos = intentos

    def __repr__(self) -> str:
        # Sin el token.
        return f"Api(repositorio={self.repositorio!r}, url={self.url!r})"

    def llamar(self, metodo: str, ruta: str, cuerpo: Mapping[str, str] | None = None) -> tuple[int, object]:
        """(status, JSON de la respuesta o None). `ruta` es relativa a `repos/<repositorio>/`."""
        url = f"{self.url}/repos/{self.repositorio}/{ruta}"
        cabeceras = {
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {self.token}",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "enrolamiento-release",
        }
        datos = None
        if cuerpo is not None:
            cabeceras["Content-Type"] = "application/json"
            datos = json.dumps(dict(cuerpo)).encode()
        ultimo = ""
        for intento in range(1, self.intentos + 1):
            if intento > 1:
                self.esperar(2.0 * 2 ** (intento - 2))
            try:
                status, leido = self.pedir(metodo, url, cabeceras, datos)
            except OSError as e:
                ultimo = type(e).__name__
                self.registrar(f"{metodo} {ruta}: {ultimo}; intento {intento} de {self.intentos}.")
                continue
            if status == 429 or status >= 500:
                ultimo = f"HTTP {status}"
                self.registrar(f"{metodo} {ruta}: {ultimo}; intento {intento} de {self.intentos}.")
                continue
            try:
                respuesta = cast("object", json.loads(leido)) if leido else None
            except ValueError:
                respuesta = None
            return status, respuesta
        msg = f"{metodo} {ruta} no contestó después de {self.intentos} intentos ({ultimo})"
        raise ErrorDeEtiqueta(msg)


def _objeto(valor: object) -> dict[str, object]:
    return cast("dict[str, object]", valor) if isinstance(valor, dict) else {}


def _detalle(status: int, cuerpo: object) -> str:
    """` (HTTP 422: Reference already exists)`, para el error."""
    mensaje = _objeto(cuerpo).get("message")
    return f" (HTTP {status}: {mensaje})" if isinstance(mensaje, str) else f" (HTTP {status})"


def _validar(etiqueta: str, commit: str) -> None:
    if not _NOMBRE.fullmatch(etiqueta):
        msg = "la etiqueta tiene que ser un nombre vX.Y.Z…"
        raise ValueError(msg)
    if not _COMMIT.fullmatch(commit):
        msg = "el commit tiene que tener 40 caracteres hexadecimales"
        raise ValueError(msg)


def commit_de_la_etiqueta(api: Api, etiqueta: str) -> str | None:
    """El commit al que apunta la etiqueta (la anotada se resuelve a su commit), o None si no existe."""
    status, cuerpo = api.llamar("GET", f"git/ref/tags/{etiqueta}")
    if status == 404:
        return None
    objeto = _objeto(_objeto(cuerpo).get("object"))
    sha = objeto.get("sha")
    if status != 200 or not isinstance(sha, str):
        msg = f"no se pudo leer {etiqueta} (HTTP {status})"
        raise ErrorDeEtiqueta(msg)
    if objeto.get("type") == "commit":
        return sha
    if objeto.get("type") != "tag":
        msg = f"{etiqueta} no apunta a un commit"
        raise ErrorDeEtiqueta(msg)
    status, cuerpo = api.llamar("GET", f"git/tags/{sha}")
    destino = _objeto(_objeto(cuerpo).get("object"))
    sha_del_destino = destino.get("sha")
    if status != 200 or destino.get("type") != "commit" or not isinstance(sha_del_destino, str):
        msg = f"no se pudo leer el objeto de {etiqueta} (HTTP {status})"
        raise ErrorDeEtiqueta(msg)
    return sha_del_destino


def _ya_existe(api: Api, etiqueta: str, commit: str, actual: str) -> str:
    if actual != commit:
        msg = f"{etiqueta} ya existe y apunta a {actual}, no a {commit}: no se mueve"
        raise ErrorDeEtiqueta(msg)
    api.registrar(f"{etiqueta} ya existía sobre {commit}; no se toca.")
    return "ya-existia"


def crear(api: Api, etiqueta: str, commit: str, mensaje: str) -> str:
    """Crea la etiqueta anotada sobre `commit`, o la deja si ya existe sobre ese commit: `creada` o `ya-existia`."""
    _validar(etiqueta, commit)
    actual = commit_de_la_etiqueta(api, etiqueta)
    if actual is not None:
        return _ya_existe(api, etiqueta, commit, actual)
    status, cuerpo = api.llamar(
        "POST", "git/tags", {"tag": etiqueta, "message": mensaje, "object": commit, "type": "commit"}
    )
    objeto = _objeto(cuerpo).get("sha")
    if status != 201 or not isinstance(objeto, str):
        msg = f"la API no creó el objeto de la etiqueta {etiqueta}{_detalle(status, cuerpo)}"
        raise ErrorDeEtiqueta(msg)
    status, cuerpo = api.llamar("POST", "git/refs", {"ref": f"refs/tags/{etiqueta}", "sha": objeto})
    if status == 201:
        api.registrar(f"{etiqueta} -> {commit}")
        return "creada"
    # 422: la referencia ya existe. La creó otro entre medio, o esta misma llamada en un intento cuya respuesta se
    # perdió.
    if status == 422:
        ahora = commit_de_la_etiqueta(api, etiqueta)
        if ahora is not None:
            return _ya_existe(api, etiqueta, commit, ahora)
    msg = f"la API no creó la referencia de {etiqueta}{_detalle(status, cuerpo)}"
    raise ErrorDeEtiqueta(msg)


def comprobar(api: Api, etiqueta: str, commit: str) -> None:
    """Lanza si `etiqueta` no existe o no apunta a `commit`."""
    _validar(etiqueta, commit)
    actual = commit_de_la_etiqueta(api, etiqueta)
    if actual is None:
        msg = f"{etiqueta} no existe"
        raise ErrorDeEtiqueta(msg)
    if actual != commit:
        msg = f"{etiqueta} apunta a {actual}, no a {commit}"
        raise ErrorDeEtiqueta(msg)
    api.registrar(f"{etiqueta} existe y apunta a {commit}.")


def borrar_de_prueba(api: Api, etiqueta: str) -> str:
    """Borra la etiqueta de prueba; si ya no existe, no hace nada: `borrada` o `no-existia`.

    Rechaza cualquier etiqueta que no sea `v0.0.0-prueba.<número>` sin llamar a la API.
    """
    if not PRUEBA.fullmatch(etiqueta):
        msg = "solo se borran etiquetas de prueba (v0.0.0-prueba.<número>)"
        raise ErrorDeEtiqueta(msg)
    status, cuerpo = api.llamar("DELETE", f"git/refs/tags/{etiqueta}")
    # 422 o 404: no existe. Puede ser porque la borró el intento anterior, cuya respuesta se perdió.
    if status in {204, 404, 422} and commit_de_la_etiqueta(api, etiqueta) is None:
        api.registrar(f"{etiqueta} borrada." if status == 204 else f"{etiqueta} no existía.")
        return "borrada" if status == 204 else "no-existia"
    msg = f"{etiqueta} no se pudo borrar{_detalle(status, cuerpo)}"
    raise ErrorDeEtiqueta(msg)


def principal(argumentos: list[str], entorno: Mapping[str, str], api: Api | None = None) -> int:
    cuantos = {"crear": 3, "existe": 2, "borrar": 1}
    orden = argumentos[0] if argumentos else ""
    token = entorno.get("GH_TOKEN", "")
    repositorio = entorno.get("GITHUB_REPOSITORY", "")
    if (
        orden not in cuantos
        or len(argumentos) - 1 != cuantos[orden]
        or (api is None and (not token or not _REPOSITORIO.fullmatch(repositorio)))
    ):
        print(USO, file=sys.stderr)
        return 2
    if api is None:
        api = Api(token, repositorio, url=entorno.get("GITHUB_API_URL") or "https://api.github.com")
    error: str | None = None
    codigo = 0
    try:
        if orden == "crear":
            crear(api, argumentos[1], argumentos[2], argumentos[3])
        elif orden == "existe":
            comprobar(api, argumentos[1], argumentos[2])
        else:
            borrar_de_prueba(api, argumentos[1])
    except ErrorDeEtiqueta as e:
        error, codigo = str(e), 1
    except ValueError as e:
        error, codigo = str(e), 2
    if error is not None:
        print(f"etiqueta: {error}", file=sys.stderr)
    return codigo


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:], os.environ))
