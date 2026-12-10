# Otro transporte: recetas

El SDK no depende de ningún cliente HTTP: por omisión usa `urllib.request`, de la biblioteca estándar. Si su
aplicación ya usa `requests`, `httpx2` o `httpx` (para reutilizar conexiones, o porque ya configuró ahí proxies o
certificados), puede pasarle al cliente un transporte propio. Un transporte es cualquier objeto con este método
(`enrolamiento.transporte.Transporte`):

```python
def enviar(
    self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
) -> Respuesta: ...
```

Lo que el SDK espera de él:

- **Devolver la respuesta tal cual, sea cual sea el status** (`Respuesta(status, cabeceras, cuerpo)`), con los nombres
  de las cabeceras en minúsculas y las repetidas unidas con `", "`. Los reintentos y los errores son del SDK.
- **No seguir redirecciones.** Un 3xx se devuelve como cualquier otra respuesta: así la cabecera `Authorization` nunca
  viaja a otro host.
- **`timeout_s` es el tope total del intento**, incluida la lectura del cuerpo: un servidor que manda un byte por vez
  no lo puede estirar. Las recetas comprueban el reloj entre parte y parte del cuerpo; una sola lectura sin datos
  puede esperar hasta `timeout_s` más (el tiempo de espera del socket), así que el peor caso es el doble. El
  transporte por omisión fija el tiempo de espera del socket en lo que queda del tope antes de cada lectura y no
  tiene ese margen.
- **Si no llega respuesta, lanzar `FallaDeRed(tiempo_agotado=..., pudo_enviarse=...)`**, fuera del bloque `except`
  (para que no lleve encadenada la excepción del cliente HTTP, con sus marcos y sus variables). `pudo_enviarse=False`
  solo cuando es seguro que no salió nada: el SDK usa ese dato para decir si la API pudo recibir el pedido.
- **No registrar ni guardar `cabeceras`**: traen la credencial.
- **Poder usarse desde varios hilos a la vez**, si su aplicación comparte el cliente.

## `requests`

`requests.Session` no se garantiza para varios hilos: la receta usa una por hilo. Respeta los proxies del entorno
(`HTTPS_PROXY`, `NO_PROXY`), como el transporte por omisión. Esta receta se prueba en la CI del SDK
(`tests/recetas/`).

```python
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
```

## `httpx2` y `httpx`

`httpx2` es el fork de `httpx` que mantiene Pydantic; la misma receta sirve
para los dos cambiando el import. `httpx.Client` se puede compartir entre hilos y también respeta los proxies del
entorno. Antes de elegir `httpx`, revise sus avisos de seguridad abiertos: el 2026-12 tenía uno sin versión corregida
sobre la descompresión de respuestas sin límite.

```python
from __future__ import annotations

import time
from collections.abc import Sequence

import httpx2 as httpx  # con httpx: import httpx

from enrolamiento.transporte import FallaDeRed, Respuesta


class TransporteHttpx:
    """`Transporte` con `httpx2` o `httpx`: un `Client` compartido entre hilos (keep-alive), sin redirecciones y con
    el tope total por intento comprobado entre parte y parte del cuerpo."""

    def __init__(self, cliente: httpx.Client | None = None) -> None:
        self._cliente = cliente if cliente is not None else httpx.Client()

    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        limite = time.monotonic() + timeout_s
        falla: FallaDeRed
        try:
            with self._cliente.stream(
                metodo, url, headers=list(cabeceras), content=cuerpo, timeout=timeout_s, follow_redirects=False
            ) as r:
                partes: list[bytes] = []
                for parte in r.iter_bytes():
                    if time.monotonic() > limite:
                        raise httpx.ReadTimeout("tope")
                    partes.append(parte)
                # `Headers.items()` ya une las repetidas con ", " y devuelve los nombres en minúsculas.
                return Respuesta(status=r.status_code, cabeceras=dict(r.headers.items()), cuerpo=b"".join(partes))
        except httpx.TransportError as e:
            # No salió nada: no se pudo conectar (incluidos el DNS y el TLS) o no hubo conexión libre.
            no_salio = isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout))
            falla = FallaDeRed(tiempo_agotado=isinstance(e, httpx.TimeoutException), pudo_enviarse=not no_salio)
        raise falla  # fuera del `except`: sin `__context__`
```

## Usarlo

<!-- Pendiente del integrador: cómo se le pasa el transporte al cliente. La forma pública fijada en el plan
(`ClienteEnrolamiento(*, usuario, apikey, ambiente, url_base, timeout_ms, max_reintentos, espera_maxima_ms,
cabeceras)`) no tiene ese parámetro todavía. -->
