"""Si una versión ya está en PyPI, y si es el paquete de este commit. Lo usa el flujo `Release` (release.yml).

Uso:
    python -I tools/release/paquete_publicado.py <versión> <commit> [<carpeta>]

`checks` lo corre sin carpeta, antes de probar nada; `verify` y `release`, con la carpeta del artifact `paquete` (el
wheel y el sdist que armó la suite), `release` justo antes de publicar. Así volver a correr el job después de
publicar no publica dos veces, y un paquete que salió de otra corrida no se etiqueta.

Escribe en stdout una palabra y sale con 0:

- `ausente`: PyPI no tiene la versión; se publica.
- `mismo-commit` (sin carpeta): PyPI la tiene y cada archivo declara este commit en su procedencia.
- `incompleta` (con carpeta): PyPI tiene una parte de los archivos, iguales byte a byte a los de la carpeta y de este
  commit; faltan otros (la subida se cortó entre un archivo y otro). Se publican los que faltan.
- `completa` (con carpeta): PyPI tiene todos los archivos de la carpeta, iguales y de este commit; no se publica.

Sale con 1, y el motivo en stderr, si PyPI tiene la versión y no es este paquete: un archivo con otro sha256, un
archivo que la carpeta no tiene, un archivo retirado (yanked), una procedencia de otro commit, de otro repositorio o de
otro flujo, o ninguna procedencia. Sale con 2 si faltan argumentos o PyPI no contesta después de reintentar.

De dónde sale cada dato:

- Los archivos y sus sha256: la API JSON, https://pypi.org/pypi/enrolamiento/<versión>/json (`urls`).
- El commit: la API de integridad (PEP 740),
  https://pypi.org/integrity/enrolamiento/<versión>/<archivo>/provenance. Cada atestación trae una declaración in-toto
  (su sujeto tiene que ser el archivo, con el sha256 que sirve PyPI) y el certificado de Fulcio con que se firmó. El
  commit es la extensión 1.3.6.1.4.1.57264.1.13 (Source Repository Digest) del certificado, y el repositorio, la
  1.3.6.1.4.1.57264.1.12 (Source Repository URI): Fulcio las escribe a partir del token de OIDC de la ejecución que
  publicó (el commit es su GITHUB_SHA). El certificado viene en DER y se lee a mano, sin dependencias: se recorre el
  TBSCertificate hasta sus extensiones ([3]) y cada una es OID + OCTET STRING, que en estas extensiones envuelve un
  UTF8String. La firma no se comprueba acá: la comprobó PyPI al aceptar la subida. Para mirarlo a mano:
  `base64 -d <<< "$CERTIFICADO" | openssl x509 -inform DER -noout -text` (RELEASING.md).

Sin dependencias, solo la biblioteca estándar de Python 3.11 o más nuevo: `release` lo corre sin instalar nada y sin
bajar el repositorio (llega en el artifact `herramientas` de `checks`).
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import cast

PROYECTO = "enrolamiento"
REPOSITORIO = "enrolamiento/enrolamiento-python"
URL_DEL_REPOSITORIO = f"https://github.com/{REPOSITORIO}"
FLUJO = "release.yml"
PYPI = "https://pypi.org"

OID_REPOSITORIO = "1.3.6.1.4.1.57264.1.12"
OID_COMMIT = "1.3.6.1.4.1.57264.1.13"

_SEMVER = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", re.ASCII)
_COMMIT = re.compile(r"[0-9a-f]{40}", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)

USO = "Uso: python -I tools/release/paquete_publicado.py <versión> <commit> [<carpeta>]"

# GET de una URL con cabeceras: (status, cuerpo). Lanza OSError si la red falla.
Pedir = Callable[[str, Mapping[str, str]], tuple[int, bytes]]
Esperar = Callable[[float], None]


class ErrorDeRegistro(Exception):
    """PyPI no contestó, o contestó algo que no se puede leer: se reintenta más tarde, no se decide nada."""


class OtroPaquete(Exception):
    """PyPI tiene la versión y no es este paquete, o no se puede saber de qué commit salió."""


class ErrorDeCertificado(Exception):
    """El certificado de una atestación no es DER válido o no trae lo esperado."""


# --- El certificado de Fulcio ---------------------------------------------------------------------------------------


def _tlv(der: bytes, pos: int, fin: int) -> tuple[int, int, int]:
    """El elemento DER que empieza en `pos`: (tag, inicio del contenido, fin del contenido)."""
    if pos + 2 > fin:
        msg = "un elemento DER cortado"
        raise ErrorDeCertificado(msg)
    tag = der[pos]
    if tag & 0x1F == 0x1F:
        msg = "un tag DER de forma larga"
        raise ErrorDeCertificado(msg)
    largo = der[pos + 1]
    pos += 2
    if largo & 0x80:
        bytes_del_largo = largo & 0x7F
        if bytes_del_largo == 0 or bytes_del_largo > 4 or pos + bytes_del_largo > fin:
            msg = "un largo DER inválido"
            raise ErrorDeCertificado(msg)
        largo = int.from_bytes(der[pos : pos + bytes_del_largo], "big")
        pos += bytes_del_largo
    if pos + largo > fin:
        msg = "un elemento DER más largo que lo que lo contiene"
        raise ErrorDeCertificado(msg)
    return tag, pos, pos + largo


def _hijos(der: bytes, inicio: int, fin: int) -> list[tuple[int, int, int]]:
    hijos: list[tuple[int, int, int]] = []
    pos = inicio
    while pos < fin:
        tag, contenido, final = _tlv(der, pos, fin)
        hijos.append((tag, contenido, final))
        pos = final
    return hijos


def _oid(contenido: bytes) -> str:
    if not contenido or contenido[-1] & 0x80:
        msg = "un OID DER inválido"
        raise ErrorDeCertificado(msg)
    arcos: list[int] = []
    valor = 0
    for byte in contenido:
        valor = (valor << 7) | (byte & 0x7F)
        if not byte & 0x80:
            arcos.append(valor)
            valor = 0
    primero = arcos[0]
    inicio = [primero // 40, primero % 40] if primero < 80 else [2, primero - 80]
    return ".".join(str(a) for a in inicio + arcos[1:])


def extensiones_del_certificado(der: bytes) -> dict[str, bytes]:
    """Las extensiones de un certificado X.509 en DER: el contenido del OCTET STRING de cada una, por su OID."""
    tag, inicio, fin = _tlv(der, 0, len(der))
    if tag != 0x30 or fin != len(der):
        msg = "el certificado no es una SEQUENCE DER"
        raise ErrorDeCertificado(msg)
    partes = _hijos(der, inicio, fin)
    if not partes or partes[0][0] != 0x30:
        msg = "el certificado no trae TBSCertificate"
        raise ErrorDeCertificado(msg)
    extensiones: dict[str, bytes] = {}
    for tag_tbs, inicio_tbs, fin_tbs in _hijos(der, partes[0][1], partes[0][2]):
        if tag_tbs != 0xA3:  # [3] EXPLICIT Extensions
            continue
        secuencia = _hijos(der, inicio_tbs, fin_tbs)
        if len(secuencia) != 1 or secuencia[0][0] != 0x30:
            msg = "las extensiones no son una SEQUENCE"
            raise ErrorDeCertificado(msg)
        for tag_ext, inicio_ext, fin_ext in _hijos(der, secuencia[0][1], secuencia[0][2]):
            campos = _hijos(der, inicio_ext, fin_ext) if tag_ext == 0x30 else []
            # Extension ::= SEQUENCE { extnID OID, critical BOOLEAN DEFAULT FALSE, extnValue OCTET STRING }
            if (
                len(campos) not in {2, 3}
                or campos[0][0] != 0x06
                or campos[-1][0] != 0x04
                or (len(campos) == 3 and campos[1][0] != 0x01)
            ):
                msg = "una extensión mal formada"
                raise ErrorDeCertificado(msg)
            oid = _oid(der[campos[0][1] : campos[0][2]])
            if oid in extensiones:
                msg = f"la extensión {oid} aparece dos veces"
                raise ErrorDeCertificado(msg)
            extensiones[oid] = der[campos[-1][1] : campos[-1][2]]
    return extensiones


def _utf8_de_la_extension(valor: bytes, oid: str) -> str:
    """El texto de una extensión de Fulcio de 1.3.6.1.4.1.57264.1.8 en adelante: un UTF8String en DER."""
    tag, inicio, fin = _tlv(valor, 0, len(valor))
    if tag != 0x0C or fin != len(valor):
        msg = f"la extensión {oid} no es un UTF8String"
        raise ErrorDeCertificado(msg)
    try:
        return valor[inicio:fin].decode("utf-8")
    except UnicodeDecodeError:
        pass
    msg = f"la extensión {oid} no es UTF-8"
    raise ErrorDeCertificado(msg)


def origen_del_certificado(der: bytes) -> tuple[str, str]:
    """(repositorio, commit) de un certificado de Fulcio: sus extensiones .1.12 y .1.13."""
    extensiones = extensiones_del_certificado(der)
    resultado: list[str] = []
    for oid in (OID_REPOSITORIO, OID_COMMIT):
        valor = extensiones.get(oid)
        if valor is None:
            msg = f"el certificado no trae la extensión {oid}"
            raise ErrorDeCertificado(msg)
        resultado.append(_utf8_de_la_extension(valor, oid))
    return resultado[0], resultado[1]


# --- PyPI -----------------------------------------------------------------------------------------------------------


def _objeto(valor: object) -> dict[str, object] | None:
    return cast("dict[str, object]", valor) if isinstance(valor, dict) else None


def _lista(valor: object) -> list[object] | None:
    return cast("list[object]", valor) if isinstance(valor, list) else None


def _texto(valor: object) -> str | None:
    return valor if isinstance(valor, str) else None


def _pedir_por_urllib(url: str, cabeceras: Mapping[str, str]) -> tuple[int, bytes]:
    if not url.startswith("https://"):
        msg = "solo https"
        raise OSError(msg)
    pedido = urllib.request.Request(url, headers=dict(cabeceras))  # noqa: S310 (https, comprobado arriba)
    try:
        with urllib.request.urlopen(pedido, timeout=30) as respuesta:  # noqa: S310
            return int(respuesta.status), respuesta.read()
    except urllib.error.HTTPError as e:
        status, cuerpo = e.code, e.read()
    return status, cuerpo


class Cliente:
    """Pide documentos JSON a PyPI, con reintentos ante errores de red, 429 y 5xx."""

    def __init__(
        self,
        *,
        base: str = PYPI,
        pedir: Pedir = _pedir_por_urllib,
        esperar: Esperar = time.sleep,
        intentos: int = 4,
    ) -> None:
        self.base = base.rstrip("/")
        self.pedir = pedir
        self.esperar = esperar
        self.intentos = intentos

    def json(self, ruta: str, aceptar: str = "application/json") -> object | None:
        """El JSON de `<base><ruta>`, o None si PyPI contesta 404."""
        url = f"{self.base}{ruta}"
        # Sin caché: importa lo que PyPI tiene ahora, no lo que tenía hace unos minutos.
        cabeceras = {"Accept": aceptar, "Cache-Control": "no-cache", "User-Agent": "enrolamiento-release"}
        ultimo = ""
        for intento in range(1, self.intentos + 1):
            if intento > 1:
                self.esperar(2.0 * 2 ** (intento - 2))
            try:
                status, cuerpo = self.pedir(url, cabeceras)
            except OSError as e:
                ultimo = type(e).__name__
                continue
            if status == 404:
                return None
            if status == 429 or status >= 500:
                ultimo = f"HTTP {status}"
                continue
            if status != 200:
                msg = f"{url} contestó HTTP {status}"
                raise ErrorDeRegistro(msg)
            try:
                return cast("object", json.loads(cuerpo))
            except ValueError:
                pass
            msg = f"{url} no contestó JSON"
            raise ErrorDeRegistro(msg)
        msg = f"{url} no contestó después de {self.intentos} intentos ({ultimo})"
        raise ErrorDeRegistro(msg)


def _archivos_en_pypi(documento: object, version: str) -> dict[str, str]:
    """Los archivos de la versión en PyPI: el sha256 de cada uno, por su nombre."""
    raiz = _objeto(documento)
    info = _objeto(raiz.get("info")) if raiz is not None else None
    urls = _lista(raiz.get("urls")) if raiz is not None else None
    nombre = _texto(info.get("name")) if info is not None else None
    if info is None or urls is None or nombre is None or nombre.lower() != PROYECTO:
        msg = f"la respuesta de PyPI no es el documento de {PROYECTO} {version}"
        raise ErrorDeRegistro(msg)
    if info.get("version") != version:
        msg = f"PyPI contestó otra versión que {version}"
        raise ErrorDeRegistro(msg)
    archivos: dict[str, str] = {}
    for entrada in urls:
        archivo = _objeto(entrada)
        digestos = _objeto(archivo.get("digests")) if archivo is not None else None
        nombre_del_archivo = _texto(archivo.get("filename")) if archivo is not None else None
        sha256 = _texto(digestos.get("sha256")) if digestos is not None else None
        if archivo is None or nombre_del_archivo is None or sha256 is None or not _SHA256.fullmatch(sha256):
            msg = f"un archivo de {PROYECTO} {version} en PyPI no trae nombre y sha256"
            raise ErrorDeRegistro(msg)
        if archivo.get("yanked") is True:
            msg = f"{nombre_del_archivo} está retirado (yanked) en PyPI: la versión no se vuelve a usar"
            raise OtroPaquete(msg)
        archivos[nombre_del_archivo] = sha256
    if not archivos:
        msg = f"PyPI tiene {PROYECTO} {version} sin archivos: sus nombres no se pueden volver a subir"
        raise OtroPaquete(msg)
    return archivos


def _base64(valor: object, que: str) -> bytes:
    texto = _texto(valor)
    if texto is not None:
        try:
            return base64.b64decode(texto, validate=True)
        except (binascii.Error, ValueError):
            pass
    msg = f"{que} no es base64"
    raise OtroPaquete(msg)


def commits_de_la_procedencia(documento: object, archivo: str, sha256: str) -> set[str]:
    """Los commits que declaran las atestaciones de `archivo` (la respuesta de la API de integridad).

    Lanza OtroPaquete si una atestación no es de este repositorio y este flujo, no describe el archivo con ese sha256,
    o su certificado no se puede leer; o si no hay ninguna.
    """
    raiz = _objeto(documento)
    paquetes = _lista(raiz.get("attestation_bundles")) if raiz is not None else None
    if paquetes is None:
        msg = f"la procedencia de {archivo} no trae attestation_bundles"
        raise OtroPaquete(msg)
    commits: set[str] = set()
    for paquete in paquetes:
        datos = _objeto(paquete)
        editor = _objeto(datos.get("publisher")) if datos is not None else None
        atestaciones = _lista(datos.get("attestations")) if datos is not None else None
        if editor is None or atestaciones is None:
            msg = f"la procedencia de {archivo} no trae publisher y attestations"
            raise OtroPaquete(msg)
        repositorio = _texto(editor.get("repository")) or ""
        if editor.get("kind") != "GitHub" or repositorio.lower() != REPOSITORIO or editor.get("workflow") != FLUJO:
            msg = f"{archivo} se publicó desde otro lugar que {REPOSITORIO}, {FLUJO}"
            raise OtroPaquete(msg)
        for atestacion in atestaciones:
            commits.add(_commit_de_la_atestacion(atestacion, archivo, sha256))
    if not commits:
        msg = f"la procedencia de {archivo} no trae ninguna atestación"
        raise OtroPaquete(msg)
    return commits


def _commit_de_la_atestacion(atestacion: object, archivo: str, sha256: str) -> str:
    datos = _objeto(atestacion)
    sobre = _objeto(datos.get("envelope")) if datos is not None else None
    material = _objeto(datos.get("verification_material")) if datos is not None else None
    if sobre is None or material is None:
        msg = f"una atestación de {archivo} no trae envelope y verification_material"
        raise OtroPaquete(msg)
    try:
        declaracion = _objeto(json.loads(_base64(sobre.get("statement"), "la declaración")))
    except ValueError:
        declaracion = None
    sujetos = _lista(declaracion.get("subject")) if declaracion is not None else None
    if sujetos is None:
        msg = f"la declaración de una atestación de {archivo} no se puede leer"
        raise OtroPaquete(msg)
    describe_el_archivo = False
    for sujeto in sujetos:
        datos_del_sujeto = _objeto(sujeto)
        digesto = _objeto(datos_del_sujeto.get("digest")) if datos_del_sujeto is not None else None
        if (
            datos_del_sujeto is not None
            and datos_del_sujeto.get("name") == archivo
            and digesto is not None
            and digesto.get("sha256") == sha256
        ):
            describe_el_archivo = True
    if not describe_el_archivo:
        msg = f"una atestación de {archivo} no describe el archivo que sirve PyPI"
        raise OtroPaquete(msg)
    error: str | None = None
    repositorio = commit = ""
    try:
        repositorio, commit = origen_del_certificado(_base64(material.get("certificate"), "el certificado"))
    except ErrorDeCertificado as e:
        error = str(e)
    if error is not None:
        msg = f"el certificado de una atestación de {archivo} no se puede leer: {error}"
        raise OtroPaquete(msg)
    if repositorio != URL_DEL_REPOSITORIO:
        msg = f"una atestación de {archivo} es de otro repositorio («{repositorio}»)"
        raise OtroPaquete(msg)
    if not _COMMIT.fullmatch(commit):
        msg = f"una atestación de {archivo} no declara un commit de 40 caracteres hexadecimales"
        raise OtroPaquete(msg)
    return commit


def estado_en_pypi(
    version: str,
    commit: str,
    locales: Mapping[str, str] | None,
    cliente: Cliente | None = None,
) -> str:
    """`ausente`, `mismo-commit`, `incompleta` o `completa` (ver el módulo). Lanza OtroPaquete o ErrorDeRegistro.

    `locales` es el sha256 de cada archivo de la carpeta, por su nombre; None, sin carpeta.
    """
    if not _SEMVER.fullmatch(version):
        msg = "la versión tiene que ser X.Y.Z"
        raise ValueError(msg)
    if not _COMMIT.fullmatch(commit):
        msg = "el commit tiene que tener 40 caracteres hexadecimales"
        raise ValueError(msg)
    pypi = cliente if cliente is not None else Cliente()
    documento = pypi.json(f"/pypi/{PROYECTO}/{version}/json")
    if documento is None:
        return "ausente"
    publicados = _archivos_en_pypi(documento, version)
    for archivo, sha256 in publicados.items():
        if locales is not None:
            if archivo not in locales:
                msg = f"PyPI tiene {archivo}, que no está en el paquete de este commit"
                raise OtroPaquete(msg)
            if locales[archivo] != sha256:
                msg = f"PyPI tiene {archivo} con sha256 {sha256}, distinto del de este commit ({locales[archivo]})"
                raise OtroPaquete(msg)
        procedencia = pypi.json(
            f"/integrity/{PROYECTO}/{version}/{archivo}/provenance",
            aceptar="application/vnd.pypi.integrity.v1+json",
        )
        if procedencia is None:
            msg = f"{archivo} está en PyPI sin procedencia: no se sabe de qué commit salió"
            raise OtroPaquete(msg)
        commits = commits_de_la_procedencia(procedencia, archivo, sha256)
        otros = sorted(commits - {commit})
        if otros:
            msg = f"{archivo} ya está en PyPI y su procedencia dice {', '.join(otros)}, no {commit}"
            raise OtroPaquete(msg)
    if locales is None:
        return "mismo-commit"
    return "completa" if set(locales) <= set(publicados) else "incompleta"


def sumas_de_la_carpeta(carpeta: Path) -> dict[str, str]:
    """El sha256 de cada archivo de la carpeta (sin subcarpetas), por su nombre."""
    sumas: dict[str, str] = {}
    for archivo in sorted(carpeta.iterdir()):
        if not archivo.is_file():
            msg = f"{archivo.name} no es un archivo"
            raise ValueError(msg)
        sumas[archivo.name] = hashlib.sha256(archivo.read_bytes()).hexdigest()
    if not sumas:
        msg = "la carpeta está vacía"
        raise ValueError(msg)
    return sumas


def principal(argumentos: list[str], cliente: Cliente | None = None) -> int:
    if len(argumentos) not in {2, 3}:
        print(USO, file=sys.stderr)
        return 2
    version, commit = argumentos[0], argumentos[1]
    error: str | None = None
    codigo = 0
    estado = ""
    try:
        locales = sumas_de_la_carpeta(Path(argumentos[2])) if len(argumentos) == 3 else None
        estado = estado_en_pypi(version, commit, locales, cliente)
    except OtroPaquete as e:
        error, codigo = str(e), 1
    except (ErrorDeRegistro, ValueError, OSError) as e:
        error, codigo = str(e) or type(e).__name__, 2
    if error is not None:
        print(f"paquete_publicado: {error}", file=sys.stderr)
        return codigo
    mensajes = {
        "ausente": f"PyPI no tiene {PROYECTO} {version}.",
        "mismo-commit": f"PyPI ya tiene {PROYECTO} {version}, de {commit}.",
        "incompleta": f"PyPI tiene una parte de {PROYECTO} {version}, de {commit}, igual a la de la carpeta.",
        "completa": f"PyPI ya tiene {PROYECTO} {version} completa, de {commit}, igual a la de la carpeta.",
    }
    print(mensajes[estado], file=sys.stderr)
    print(estado)
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
