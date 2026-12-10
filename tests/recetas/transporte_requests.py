# La receta de `requests` del README (docs/recetas.md), probada en test_transporte_requests.py.
# Sin `requests` instalado, mypy y pyright no tienen sus tipos: estas dos líneas evitan que eso los haga fallar. Con
# `requests` y `types-requests` instalados no cambian nada.
# mypy: disable-error-code="import-not-found,import-untyped"
# pyright: reportMissingImports=false, reportMissingModuleSource=false, reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
from __future__ import annotations

import threading
import time
from collections.abc import Sequence

import requests
from urllib3.exceptions import HTTPError, NewConnectionError
from urllib3.exceptions import TimeoutError as Urllib3TimeoutError

from enrolamiento.transporte import FallaDeRed, Respuesta


class TransporteRequests:
    """`Transporte` con `requests`: una `Session` por hilo (keep-alive), sin redirecciones y con el tope total por
    intento comprobado entre parte y parte del cuerpo."""

    def __init__(self) -> None:
        self._local = threading.local()

    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        limite = time.monotonic() + timeout_s
        sesion = getattr(self._local, "sesion", None)
        if sesion is None:
            sesion = self._local.sesion = requests.Session()
        falla: FallaDeRed
        try:
            with sesion.request(
                metodo, url, headers=dict(cabeceras), data=cuerpo, timeout=timeout_s, allow_redirects=False, stream=True
            ) as r:
                # De un 3xx, requests ya leyó el cuerpo (para `Response.next`); del resto se lee por partes.
                partes: list[bytes] = [r.content] if r.is_redirect else []
                while not r.is_redirect and (parte := r.raw.read1(64 * 1024, decode_content=True)):
                    if time.monotonic() > limite:
                        raise requests.ReadTimeout
                    partes.append(parte)
                minusculas = {(k.lower() if k.isascii() else k): v for k, v in r.headers.items()}
                return Respuesta(status=r.status_code, cabeceras=minusculas, cuerpo=b"".join(partes))
        except (requests.RequestException, HTTPError, OSError) as e:  # `r.raw` lanza las de urllib3
            # No salió nada: no se pudo conectar (incluido el DNS) o falló el TLS.
            causa = getattr(e.args[0], "reason", None) if e.args else None
            no_salio = isinstance(e, (requests.ConnectTimeout, requests.exceptions.SSLError)) or isinstance(
                causa, NewConnectionError
            )
            tiempo_agotado = isinstance(e, (requests.Timeout, Urllib3TimeoutError, TimeoutError))
            falla = FallaDeRed(tiempo_agotado=tiempo_agotado, pudo_enviarse=not no_salio)
        raise falla  # fuera del `except`: sin `__context__`
