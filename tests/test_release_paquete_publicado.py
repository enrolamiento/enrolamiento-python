"""tools/release/paquete_publicado.py: si una versión ya está en PyPI y si es el paquete de este commit.

PyPI se simula con respuestas armadas a mano; los certificados de Fulcio, con un codificador DER mínimo y con uno
real, de una publicación del proyecto sigstore-python (su procedencia en PyPI), para probar el lector contra lo que
Fulcio emite de verdad. Es el criterio de `scripts/paquete-publicado.mjs` del SDK de Node: el job `release` que
reintenta con la versión ya en PyPI sigue solo con los mismos sha256 y el mismo commit.
"""

from __future__ import annotations

import base64
import hashlib
import importlib.util
import json
import subprocess
import sys
from collections.abc import Mapping
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

RAIZ = Path(__file__).resolve().parent.parent
SCRIPT = RAIZ / "tools" / "release" / "paquete_publicado.py"


def _cargar() -> ModuleType:
    spec = importlib.util.spec_from_file_location("_release_paquete_publicado", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


pp = _cargar()

VERSION = "0.1.0"
COMMIT = "a" * 40
OTRO_COMMIT = "b" * 40
WHEEL = f"enrolamiento-{VERSION}-py3-none-any.whl"
SDIST = f"enrolamiento-{VERSION}.tar.gz"
BYTES = {WHEEL: b"el wheel", SDIST: b"el sdist"}
SUMAS = {nombre: hashlib.sha256(contenido).hexdigest() for nombre, contenido in BYTES.items()}
REPO = "https://github.com/enrolamiento/enrolamiento-python"

CERTIFICADO_REAL = (
    "MIIG/jCCBoOgAwIBAgIUeLtvFymA1HvXY/B2RsoAtckqF3swCgYIKoZIzj0EAwMwNzEVMBMGA1UEChMMc2lnc3RvcmUuZGV2MR4w"
    "HAYDVQQDExVzaWdzdG9yZS1pbnRlcm1lZGlhdGUwHhcNMjYxMTIyMjAxOTMxWhcNMjYxMTIyMjAyOTMxWjAAMFkwEwYHKoZIzj0C"
    "AQYIKoZIzj0DAQcDQgAEyiZweBIamE5UuNROn0qn75r8ATl6VwtplYgmPxsg0OmQVUAs+YXvWRGYs+grnNrZT++x2tyqOsoJp3YO"
    "o+l8i6OCBaIwggWeMA4GA1UdDwEB/wQEAwIHgDATBgNVHSUEDDAKBggrBgEFBQcDAzAfBgNVHSMEGDAWgBTf0+nPViQRlvmo2Oko"
    "VaLGLhhkPzBoBgNVHREBAf8EXjBchlpodHRwczovL2dpdGh1Yi5jb20vc2lnc3RvcmUvc2lnc3RvcmUtcHl0aG9uLy5naXRodWIv"
    "d29ya2Zsb3dzL3JlbGVhc2UueW1sQHJlZnMvdGFncy92NC42LjAwOQYKKwYBBAGDvzABAQQraHR0cHM6Ly90b2tlbi5hY3Rpb25z"
    "LmdpdGh1YnVzZXJjb250ZW50LmNvbTAVBgorBgEEAYO/MAECBAdyZWxlYXNlMDYGCisGAQQBg78wAQMEKGMyZTNmOTNlMGNiYzI3"
    "YWZkYzJhNTJlZDAwMmUxNmExNjRjMDNjNDgwFQYKKwYBBAGDvzABBAQHUmVsZWFzZTAmBgorBgEEAYO/MAEFBBhzaWdzdG9yZS9z"
    "aWdzdG9yZS1weXRob24wHgYKKwYBBAGDvzABBgQQcmVmcy90YWdzL3Y0LjYuMDA7BgorBgEEAYO/MAEIBC0MK2h0dHBzOi8vdG9r"
    "ZW4uYWN0aW9ucy5naXRodWJ1c2VyY29udGVudC5jb20wagYKKwYBBAGDvzABCQRcDFpodHRwczovL2dpdGh1Yi5jb20vc2lnc3Rv"
    "cmUvc2lnc3RvcmUtcHl0aG9uLy5naXRodWIvd29ya2Zsb3dzL3JlbGVhc2UueW1sQHJlZnMvdGFncy92NC42LjAwOAYKKwYBBAGD"
    "vzABCgQqDChjMmUzZjkzZTBjYmMyN2FmZGMyYTUyZWQwMDJlMTZhMTY0YzAzYzQ4MB0GCisGAQQBg78wAQsEDwwNZ2l0aHViLWhv"
    "c3RlZDA7BgorBgEEAYO/MAEMBC0MK2h0dHBzOi8vZ2l0aHViLmNvbS9zaWdzdG9yZS9zaWdzdG9yZS1weXRob24wOAYKKwYBBAGD"
    "vzABDQQqDChjMmUzZjkzZTBjYmMyN2FmZGMyYTUyZWQwMDJlMTZhMTY0YzAzYzQ4MCAGCisGAQQBg78wAQ4EEgwQcmVmcy90YWdz"
    "L3Y0LjYuMDAZBgorBgEEAYO/MAEPBAsMCTQ0NzY5MTA4NjArBgorBgEEAYO/MAEQBB0MG2h0dHBzOi8vZ2l0aHViLmNvbS9zaWdz"
    "dG9yZTAYBgorBgEEAYO/MAERBAoMCDcxMDk2MzUzMGoGCisGAQQBg78wARIEXAxaaHR0cHM6Ly9naXRodWIuY29tL3NpZ3N0b3Jl"
    "L3NpZ3N0b3JlLXB5dGhvbi8uZ2l0aHViL3dvcmtmbG93cy9yZWxlYXNlLnltbEByZWZzL3RhZ3MvdjQuNi4wMDgGCisGAQQBg78w"
    "ARMEKgwoYzJlM2Y5M2UwY2JjMjdhZmRjMmE1MmVkMDAyZTE2YTE2NGMwM2M0ODAXBgorBgEEAYO/MAEUBAkMB3JlbGVhc2UwXwYK"
    "KwYBBAGDvzABFQRRDE9odHRwczovL2dpdGh1Yi5jb20vc2lnc3RvcmUvc2lnc3RvcmUtcHl0aG9uL2FjdGlvbnMvcnVucy80NTA2"
    "NTcwMzk1OS9hdHRlbXB0cy8xMBYGCisGAQQBg78wARYECAwGcHVibGljMEIGCisGAQQBg78wARgENAwycmVwbzpzaWdzdG9yZS9z"
    "aWdzdG9yZS1weXRob246cmVmOnJlZnMvdGFncy92NC42LjAwgYkGCisGAQQB1nkCBAIEewR5AHcAdQDdPTBqxscRMmMZHhyZZzcC"
    "okpeuN48rf+HinKALynujgAAAaIE6fekAAAEAwBGMEQCICxDBpwYJ3vxfR0ze70woZ5lf6U3vtzPsoBhlN+ZTogIAiBQ7UPZ4rSd"
    "HG52NDxbq6QfsLKRg69nWyOPk8AXbRPP3DAKBggqhkjOPQQDAwNpADBmAjEA0cDnPgyD1iToHnx2OCFGIsSYE0JF+p6mOZ5XGsqy"
    "RDpbprxEbYTlQeMfEXvnBd8hAjEA47IZt3QSf49ruJUl5QRboemN5uT6ym/UMxdTi/Ti4bEmwJS3D86pxs5iLPlQu+Mh"
)


# --- DER mínimo -----------------------------------------------------------------------------------------------------


def _der(tag: int, contenido: bytes) -> bytes:
    largo = len(contenido)
    if largo < 0x80:
        return bytes([tag, largo]) + contenido
    crudo = largo.to_bytes((largo.bit_length() + 7) // 8, "big")
    return bytes([tag, 0x80 | len(crudo)]) + crudo + contenido


def _oid(texto: str) -> bytes:
    arcos = [int(a) for a in texto.split(".")]
    cuerpo = bytearray()
    for arco in [40 * arcos[0] + arcos[1], *arcos[2:]]:
        resto = arco
        grupos = [resto & 0x7F]
        resto >>= 7
        while resto:
            grupos.append(0x80 | (resto & 0x7F))
            resto >>= 7
        cuerpo.extend(reversed(grupos))
    return _der(0x06, bytes(cuerpo))


def _extension(oid: str, valor: bytes, *, critica: bool = False) -> bytes:
    critico = _der(0x01, b"\xff") if critica else b""
    return _der(0x30, _oid(oid) + critico + _der(0x04, valor))


def _utf8(texto: str) -> bytes:
    return _der(0x0C, texto.encode())


def _certificado(extensiones: list[bytes]) -> bytes:
    algoritmo = _der(0x30, _oid("1.2.840.10045.4.3.3"))
    tbs = _der(
        0x30,
        _der(0xA0, _der(0x02, b"\x02"))
        + _der(0x02, b"\x01")
        + algoritmo
        + _der(0x30, b"")
        + _der(0x30, _der(0x17, b"261122201931Z") * 2)
        + _der(0x30, b"")
        + _der(0x30, algoritmo + _der(0x03, b"\x00\x04"))
        + _der(0xA3, _der(0x30, b"".join(extensiones))),
    )
    return _der(0x30, tbs + algoritmo + _der(0x03, b"\x00firma"))


def _de_fulcio(repositorio: str = REPO, commit: str = COMMIT) -> bytes:
    return _certificado(
        [
            _extension("2.5.29.15", _der(0x03, b"\x07\x80"), critica=True),
            _extension("1.3.6.1.4.1.57264.1.3", commit.encode()),  # la vieja, sin DER: no se usa
            _extension("1.3.6.1.4.1.57264.1.12", _utf8(repositorio)),
            _extension("1.3.6.1.4.1.57264.1.13", _utf8(commit)),
        ]
    )


# --- PyPI simulado --------------------------------------------------------------------------------------------------


def _b64(datos: bytes) -> str:
    return base64.b64encode(datos).decode()


def _atestacion(archivo: str, sha256: str, certificado: bytes) -> dict[str, Any]:
    declaracion = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": [{"name": archivo, "digest": {"sha256": sha256}}],
        "predicateType": "https://docs.pypi.org/attestations/publish/v1",
        "predicate": None,
    }
    return {
        "version": 1,
        "verification_material": {"certificate": _b64(certificado), "transparency_entries": []},
        "envelope": {"statement": _b64(json.dumps(declaracion).encode()), "signature": _b64(b"firma")},
    }


def _procedencia(
    archivo: str,
    sha256: str,
    certificado: bytes | None = None,
    publisher: dict[str, Any] | None = None,
) -> dict[str, Any]:
    editor = publisher or {
        "kind": "GitHub",
        "repository": "enrolamiento/enrolamiento-python",
        "workflow": "release.yml",
        "environment": "release",
    }
    return {
        "version": 1,
        "attestation_bundles": [
            {"publisher": editor, "attestations": [_atestacion(archivo, sha256, certificado or _de_fulcio())]}
        ],
    }


def _version(archivos: Mapping[str, str], *, yanked: bool = False) -> dict[str, Any]:
    return {
        "info": {"name": "enrolamiento", "version": VERSION},
        "urls": [
            {"filename": nombre, "digests": {"sha256": sha256, "md5": "x"}, "yanked": yanked}
            for nombre, sha256 in archivos.items()
        ],
    }


class PyPI:
    """Respuestas por URL: (status, cuerpo JSON u bytes); una URL que no está contesta 404."""

    def __init__(self, respuestas: dict[str, list[tuple[int, object]] | tuple[int, object]]) -> None:
        self.respuestas = respuestas
        self.pedidos: list[tuple[str, dict[str, str]]] = []
        self.esperas: list[float] = []

    def pedir(self, url: str, cabeceras: Mapping[str, str]) -> tuple[int, bytes]:
        self.pedidos.append((url, dict(cabeceras)))
        respuesta = self.respuestas.get(url, (404, {"message": "Not Found"}))
        if isinstance(respuesta, list):
            respuesta = respuesta.pop(0) if len(respuesta) > 1 else respuesta[0]
        status, cuerpo = respuesta
        if isinstance(cuerpo, OSError):
            raise cuerpo
        return status, cuerpo if isinstance(cuerpo, bytes) else json.dumps(cuerpo).encode()

    def cliente(self) -> object:
        return pp.Cliente(pedir=self.pedir, esperar=self.esperas.append)


URL_VERSION = f"https://pypi.org/pypi/enrolamiento/{VERSION}/json"


def _url_procedencia(archivo: str) -> str:
    return f"https://pypi.org/integrity/enrolamiento/{VERSION}/{archivo}/provenance"


def _publicada(
    archivos: Mapping[str, str] = SUMAS,
    certificado: bytes | None = None,
) -> dict[str, list[tuple[int, object]] | tuple[int, object]]:
    respuestas: dict[str, list[tuple[int, object]] | tuple[int, object]] = {URL_VERSION: (200, _version(archivos))}
    for nombre, sha256 in archivos.items():
        respuestas[_url_procedencia(nombre)] = (200, _procedencia(nombre, sha256, certificado))
    return respuestas


# --- El certificado -------------------------------------------------------------------------------------------------


def test_lee_el_repositorio_y_el_commit_de_un_certificado_real_de_fulcio() -> None:
    der = base64.b64decode(CERTIFICADO_REAL)
    assert pp.origen_del_certificado(der) == (
        "https://github.com/sigstore/sigstore-python",
        "c2e3f93e0cbc27afdc2a52ed002e16a164c03c48",
    )
    extensiones = pp.extensiones_del_certificado(der)
    assert "2.5.29.17" in extensiones  # Subject Alternative Name, crítica
    assert "1.3.6.1.4.1.57264.1.24" in extensiones


def test_lee_un_certificado_armado() -> None:
    assert pp.origen_del_certificado(_de_fulcio(commit=OTRO_COMMIT)) == (REPO, OTRO_COMMIT)


def test_un_largo_de_dos_y_tres_bytes() -> None:
    largo = "x" * 300
    assert pp.origen_del_certificado(_de_fulcio(repositorio=largo)) == (largo, COMMIT)
    enorme = "y" * 70_000
    assert pp.origen_del_certificado(_de_fulcio(repositorio=enorme))[0] == enorme


@pytest.mark.parametrize(
    ("der", "mensaje"),
    [
        (b"", "cortado"),
        (b"\x30", "cortado"),
        (b"\x30\x05\x00", "más largo"),
        (b"\x30\x80\x00\x00", "largo DER inválido"),
        (b"\x30\x85\x00\x00\x00\x00\x01\x00", "largo DER inválido"),
        (b"\x1f\x01\x00", "forma larga"),
        (b"\x04\x00", "no es una SEQUENCE"),
        (_der(0x30, b"") + b"\x00", "no es una SEQUENCE"),
        (_der(0x30, b""), "no trae TBSCertificate"),
        (_der(0x30, _der(0x30, _der(0xA3, _der(0x04, b"")))), "no son una SEQUENCE"),
        (_der(0x30, _der(0x30, _der(0xA3, _der(0x30, _der(0x30, _oid("1.2.3")))))), "mal formada"),
        (_der(0x30, _der(0x30, _der(0xA3, _der(0x30, _der(0x04, b""))))), "mal formada"),
        (
            _der(
                0x30, _der(0x30, _der(0xA3, _der(0x30, _der(0x30, _oid("1.2.3") + _der(0x02, b"") + _der(0x04, b"")))))
            ),
            "mal formada",
        ),
        (_der(0x30, _der(0x30, _der(0xA3, _der(0x30, _der(0x30, _der(0x06, b"\x81") + _der(0x04, b"")))))), "OID"),
        (_der(0x30, _der(0x30, _der(0xA3, _der(0x30, _der(0x30, _der(0x06, b"") + _der(0x04, b"")))))), "OID"),
        (_certificado([_extension("1.2.3", b""), _extension("1.2.3", b"")]), "dos veces"),
    ],
)
def test_un_der_mal_formado_no_se_lee(der: bytes, mensaje: str) -> None:
    with pytest.raises(pp.ErrorDeCertificado, match=mensaje):
        pp.origen_del_certificado(der)


def test_los_oid_de_arco_grande_y_del_arco_2() -> None:
    der = _certificado([_extension("2.999.3", b""), _extension("1.3.6.1.4.1.57264.1.13", _utf8(COMMIT))])
    assert set(pp.extensiones_del_certificado(der)) == {"2.999.3", "1.3.6.1.4.1.57264.1.13"}


@pytest.mark.parametrize(
    ("extensiones", "mensaje"),
    [
        ([_extension("1.3.6.1.4.1.57264.1.13", _utf8(COMMIT))], r"no trae la extensión 1\.3\.6\.1\.4\.1\.57264\.1\.12"),
        ([_extension("1.3.6.1.4.1.57264.1.12", _utf8(REPO))], r"no trae la extensión 1\.3\.6\.1\.4\.1\.57264\.1\.13"),
        (
            [
                _extension("1.3.6.1.4.1.57264.1.12", _utf8(REPO)),
                _extension("1.3.6.1.4.1.57264.1.13", _der(0x13, COMMIT.encode())),
            ],
            "no es un UTF8String",
        ),
        (
            [
                _extension("1.3.6.1.4.1.57264.1.12", _utf8(REPO)),
                _extension("1.3.6.1.4.1.57264.1.13", _utf8(COMMIT) + b"\x00"),
            ],
            "no es un UTF8String",
        ),
        (
            [
                _extension("1.3.6.1.4.1.57264.1.12", _der(0x0C, b"\xff")),
                _extension("1.3.6.1.4.1.57264.1.13", _utf8(COMMIT)),
            ],
            "no es UTF-8",
        ),
    ],
)
def test_sin_las_extensiones_de_fulcio_no_hay_origen(extensiones: list[bytes], mensaje: str) -> None:
    with pytest.raises(pp.ErrorDeCertificado, match=mensaje):
        pp.origen_del_certificado(_certificado(extensiones))


# --- La versión en PyPI ---------------------------------------------------------------------------------------------


def test_version_ausente() -> None:
    pypi = PyPI({})
    assert pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente()) == "ausente"
    assert [url for url, _ in pypi.pedidos] == [URL_VERSION]
    cabeceras = pypi.pedidos[0][1]
    assert cabeceras["Accept"] == "application/json"
    assert cabeceras["Cache-Control"] == "no-cache"


def test_mismos_sha256_y_mismo_commit_esta_completa() -> None:
    pypi = PyPI(_publicada())
    assert pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente()) == "completa"
    integridad = [c for url, c in pypi.pedidos if "/integrity/" in url]
    assert len(integridad) == 2
    assert all(c["Accept"] == "application/vnd.pypi.integrity.v1+json" for c in integridad)


def test_sin_carpeta_solo_mira_el_commit() -> None:
    assert pp.estado_en_pypi(VERSION, COMMIT, None, PyPI(_publicada()).cliente()) == "mismo-commit"


def test_una_parte_publicada_esta_incompleta() -> None:
    pypi = PyPI(_publicada({WHEEL: SUMAS[WHEEL]}))
    assert pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente()) == "incompleta"


def test_sha256_distinto_falla() -> None:
    pypi = PyPI(_publicada({WHEEL: "c" * 64, SDIST: SUMAS[SDIST]}))
    with pytest.raises(pp.OtroPaquete, match=f"{WHEEL} con sha256 c+, distinto"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente())


def test_un_archivo_que_la_carpeta_no_tiene_falla() -> None:
    otro = f"enrolamiento-{VERSION}-py3-none-win_amd64.whl"
    pypi = PyPI(_publicada({**SUMAS, otro: "d" * 64}))
    with pytest.raises(pp.OtroPaquete, match="no está en el paquete de este commit"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente())


def test_commit_distinto_falla() -> None:
    pypi = PyPI(_publicada(certificado=_de_fulcio(commit=OTRO_COMMIT)))
    with pytest.raises(pp.OtroPaquete, match=f"su procedencia dice {OTRO_COMMIT}, no {COMMIT}"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente())
    with pytest.raises(pp.OtroPaquete, match="su procedencia dice"):
        pp.estado_en_pypi(VERSION, COMMIT, None, PyPI(_publicada(certificado=_de_fulcio(commit=OTRO_COMMIT))).cliente())


def test_dos_atestaciones_una_de_otro_commit_falla() -> None:
    respuestas = _publicada()
    procedencia = _procedencia(WHEEL, SUMAS[WHEEL])
    procedencia["attestation_bundles"][0]["attestations"].append(
        _atestacion(WHEEL, SUMAS[WHEEL], _de_fulcio(commit=OTRO_COMMIT))
    )
    respuestas[_url_procedencia(WHEEL)] = (200, procedencia)
    with pytest.raises(pp.OtroPaquete, match=OTRO_COMMIT):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente())


def test_otro_repositorio_en_el_certificado_falla() -> None:
    pypi = PyPI(_publicada(certificado=_de_fulcio(repositorio="https://github.com/otro/enrolamiento-python")))
    with pytest.raises(pp.OtroPaquete, match="de otro repositorio"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente())


@pytest.mark.parametrize(
    "editor",
    [
        {"kind": "GitLab", "repository": "enrolamiento/enrolamiento-python", "workflow": "release.yml"},
        {"kind": "GitHub", "repository": "otro/enrolamiento-python", "workflow": "release.yml"},
        {"kind": "GitHub", "repository": "enrolamiento/enrolamiento-python", "workflow": "ci.yml"},
        {"kind": "GitHub", "workflow": "release.yml"},
    ],
)
def test_otro_editor_de_confianza_falla(editor: dict[str, Any]) -> None:
    respuestas = _publicada()
    respuestas[_url_procedencia(WHEEL)] = (200, _procedencia(WHEEL, SUMAS[WHEEL], publisher=editor))
    with pytest.raises(pp.OtroPaquete, match="desde otro lugar"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente())


def test_el_repositorio_del_editor_no_distingue_mayusculas() -> None:
    respuestas = _publicada()
    editor = {"kind": "GitHub", "repository": "Enrolamiento/Enrolamiento-Python", "workflow": "release.yml"}
    respuestas[_url_procedencia(WHEEL)] = (200, _procedencia(WHEEL, SUMAS[WHEEL], publisher=editor))
    assert pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente()) == "completa"


def test_sin_procedencia_falla() -> None:
    respuestas = _publicada()
    del respuestas[_url_procedencia(SDIST)]
    with pytest.raises(pp.OtroPaquete, match=f"{SDIST} está en PyPI sin procedencia"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente())


def test_una_atestacion_de_otro_archivo_falla() -> None:
    respuestas = _publicada()
    respuestas[_url_procedencia(WHEEL)] = (200, _procedencia(SDIST, SUMAS[SDIST]))
    with pytest.raises(pp.OtroPaquete, match="no describe el archivo"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente())


def test_una_atestacion_con_otro_sha256_falla() -> None:
    respuestas = _publicada()
    respuestas[_url_procedencia(WHEEL)] = (200, _procedencia(WHEEL, "e" * 64))
    with pytest.raises(pp.OtroPaquete, match="no describe el archivo"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente())


BORRAR = object()
_ATESTACION: tuple[str | int, ...] = ("attestation_bundles", 0, "attestations", 0)


@pytest.mark.parametrize(
    ("ruta", "valor", "mensaje"),
    [
        (("attestation_bundles",), BORRAR, "no trae attestation_bundles"),
        (("attestation_bundles",), [], "no trae ninguna atestación"),
        (("attestation_bundles", 0, "publisher"), BORRAR, "no trae publisher y attestations"),
        (("attestation_bundles", 0, "attestations"), [], "no trae ninguna atestación"),
        ((*_ATESTACION, "envelope"), BORRAR, "no trae envelope"),
        ((*_ATESTACION, "envelope", "statement"), "no es base64!", "la declaración no es base64"),
        ((*_ATESTACION, "envelope", "statement"), _b64(b"{"), "no se puede leer"),
        ((*_ATESTACION, "envelope", "statement"), _b64(b"[]"), "no se puede leer"),
        ((*_ATESTACION, "verification_material", "certificate"), 1, "el certificado no es base64"),
        (
            (*_ATESTACION, "verification_material", "certificate"),
            _b64(b"\x30\x00"),
            "certificado de una atestación de .* no se puede leer: el certificado no trae TBSCertificate",
        ),
    ],
)
def test_una_procedencia_que_no_se_puede_leer_falla(ruta: tuple[str | int, ...], valor: object, mensaje: str) -> None:
    respuestas = _publicada()
    procedencia = _procedencia(WHEEL, SUMAS[WHEEL])
    contenedor: Any = procedencia
    for paso in ruta[:-1]:
        contenedor = contenedor[paso]
    if valor is BORRAR:
        del contenedor[ruta[-1]]
    else:
        contenedor[ruta[-1]] = valor
    respuestas[_url_procedencia(WHEEL)] = (200, procedencia)
    with pytest.raises(pp.OtroPaquete, match=mensaje):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente())


def test_un_commit_que_no_es_de_40_hexadecimales_falla() -> None:
    pypi = PyPI(_publicada(certificado=_de_fulcio(commit="main")))
    with pytest.raises(pp.OtroPaquete, match="no declara un commit"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente())


def test_un_archivo_retirado_falla() -> None:
    respuestas = _publicada()
    respuestas[URL_VERSION] = (200, _version(SUMAS, yanked=True))
    with pytest.raises(pp.OtroPaquete, match="retirado"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente())


def test_la_version_sin_archivos_falla() -> None:
    with pytest.raises(pp.OtroPaquete, match="sin archivos"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI({URL_VERSION: (200, _version({}))}).cliente())


@pytest.mark.parametrize(
    "documento",
    [
        [],
        {"info": {"name": "otro", "version": VERSION}, "urls": []},
        {"info": {"name": "enrolamiento", "version": "0.0.9"}, "urls": []},
        {"info": {"name": "enrolamiento", "version": VERSION}},
        {"info": {"name": "enrolamiento", "version": VERSION}, "urls": [{"filename": WHEEL}]},
        {
            "info": {"name": "enrolamiento", "version": VERSION},
            "urls": [{"filename": WHEEL, "digests": {"sha256": "X"}}],
        },
    ],
)
def test_un_documento_de_pypi_que_no_se_entiende_es_error_de_registro(documento: object) -> None:
    with pytest.raises(pp.ErrorDeRegistro):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI({URL_VERSION: (200, documento)}).cliente())


def test_el_nombre_del_proyecto_no_distingue_mayusculas() -> None:
    respuestas = _publicada()
    documento = _version(SUMAS)
    documento["info"]["name"] = "Enrolamiento"
    respuestas[URL_VERSION] = (200, documento)
    assert pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI(respuestas).cliente()) == "completa"


def test_reintenta_la_red_429_y_5xx_y_despues_decide() -> None:
    respuestas = _publicada()
    respuestas[URL_VERSION] = [(503, b""), (429, b""), (0, OSError("red")), (200, _version(SUMAS))]
    pypi = PyPI(respuestas)
    assert pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente()) == "completa"
    assert pypi.esperas == [2.0, 4.0, 8.0]


def test_pypi_que_no_contesta_es_error_de_registro() -> None:
    pypi = PyPI({URL_VERSION: (502, b"")})
    with pytest.raises(pp.ErrorDeRegistro, match="no contestó después de 4 intentos"):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, pypi.cliente())
    assert len(pypi.pedidos) == 4


@pytest.mark.parametrize(("status", "cuerpo"), [(403, b"{}"), (200, b"<html>")])
def test_una_respuesta_inesperada_es_error_de_registro(status: int, cuerpo: bytes) -> None:
    with pytest.raises(pp.ErrorDeRegistro):
        pp.estado_en_pypi(VERSION, COMMIT, SUMAS, PyPI({URL_VERSION: (status, cuerpo)}).cliente())


@pytest.mark.parametrize(("version", "commit"), [("v0.1.0", COMMIT), ("0.1", COMMIT), (VERSION, "A" * 40)])
def test_argumentos_mal_formados(version: str, commit: str) -> None:
    with pytest.raises(ValueError, match="tiene que"):
        pp.estado_en_pypi(version, commit, None, PyPI({}).cliente())


def test_el_cliente_por_omision_solo_habla_https() -> None:
    with pytest.raises(OSError, match="solo https"):
        pp._pedir_por_urllib("http://pypi.org/", {})


# --- La línea de comandos -------------------------------------------------------------------------------------------


@pytest.fixture
def carpeta(tmp_path: Path) -> Path:
    for nombre, contenido in BYTES.items():
        (tmp_path / nombre).write_bytes(contenido)
    return tmp_path


def test_principal_con_carpeta(carpeta: Path, capsys: pytest.CaptureFixture[str]) -> None:
    pypi = PyPI(_publicada({WHEEL: SUMAS[WHEEL]}))
    assert pp.principal([VERSION, COMMIT, str(carpeta)], pypi.cliente()) == 0
    salida = capsys.readouterr()
    assert salida.out == "incompleta\n"
    assert "una parte" in salida.err


@pytest.mark.parametrize(
    ("respuestas", "estado"),
    [({}, "ausente"), (_publicada(), "mismo-commit")],
)
def test_principal_sin_carpeta(
    respuestas: dict[str, tuple[int, object]], estado: str, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pp.principal([VERSION, COMMIT], PyPI(dict(respuestas)).cliente()) == 0
    assert capsys.readouterr().out == f"{estado}\n"


def test_principal_sale_con_1_si_es_otro_paquete(carpeta: Path, capsys: pytest.CaptureFixture[str]) -> None:
    (carpeta / WHEEL).write_bytes(b"otro wheel")
    assert pp.principal([VERSION, COMMIT, str(carpeta)], PyPI(_publicada()).cliente()) == 1
    salida = capsys.readouterr()
    assert salida.out == ""
    assert salida.err.startswith("paquete_publicado: PyPI tiene")


def test_principal_sale_con_2_si_pypi_no_contesta(capsys: pytest.CaptureFixture[str]) -> None:
    assert pp.principal([VERSION, COMMIT], PyPI({URL_VERSION: (500, b"")}).cliente()) == 2
    assert capsys.readouterr().out == ""


def test_principal_sale_con_2_con_una_carpeta_vacia_o_que_no_existe(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert pp.principal([VERSION, COMMIT, str(tmp_path)], PyPI({}).cliente()) == 2
    assert "vacía" in capsys.readouterr().err
    assert pp.principal([VERSION, COMMIT, str(tmp_path / "no")], PyPI({}).cliente()) == 2
    (tmp_path / "sub").mkdir()
    assert pp.principal([VERSION, COMMIT, str(tmp_path)], PyPI({}).cliente()) == 2
    assert "no es un archivo" in capsys.readouterr().err


def test_la_linea_de_comandos_sin_argumentos_sale_con_2() -> None:
    resultado = subprocess.run(
        [sys.executable, "-X", "utf8", "-I", str(SCRIPT), VERSION],
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
    )
    assert resultado.returncode == 2
    assert resultado.stderr.startswith("Uso:")


def test_la_linea_de_comandos_rechaza_una_version_mal_formada_sin_usar_la_red() -> None:
    resultado = subprocess.run(
        [sys.executable, "-X", "utf8", "-I", str(SCRIPT), "1.0", COMMIT],
        capture_output=True,
        text=True,
        check=False,
        encoding="utf-8",
    )
    assert resultado.returncode == 2
    assert "X.Y.Z" in resultado.stderr
