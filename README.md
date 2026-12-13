# enrolamiento

SDK oficial de la [API de Enrolamiento](https://developers.enrolamiento.cl) para Python: certificación de emisores de
documentos tributarios electrónicos ante el SII, folios (CAF), certificados digitales, datos de empresas,
portabilidad y respaldos MiPyme. Arma la autenticación, clasifica los errores, reintenta lo que el contrato de la API
permite reintentar y verifica los webhooks. No tiene dependencias: usa `urllib`, de la biblioteca estándar, y si usted
ya usa `requests`, `httpx2` o `httpx`, puede pasarle el suyo.

## Instalación

<!-- readme: no se ejecuta: es un comando de la consola -->
```sh
pip install enrolamiento
```

Con [uv](https://docs.astral.sh/uv/), `uv add enrolamiento`. Requiere Python 3.11 o posterior. Vea
[Compatibilidad](#compatibilidad).

## Probar sin cuenta

El sandbox, `URL_DEL_SANDBOX` (`https://sandbox.enrolamiento.cl`), responde los ejemplos del contrato, sin estado y
sin tocar el SII. Acepta cualquier usuario y APIKey: use valores de prueba, nunca su APIKey real. Es compartido y
admite 5 llamadas por segundo.

```python
from enrolamiento import URL_DEL_SANDBOX, ClienteEnrolamiento

# El sandbox responde los ejemplos del contrato, sin estado: sirve cualquier usuario y APIKey de prueba.
cliente = ClienteEnrolamiento(url_base=URL_DEL_SANDBOX, usuario="11111111-1", apikey="cualquiera", ambiente=0)

estadisticas = cliente.certificaciones.v1.stats()
print("Certificaciones en el sandbox:", (estadisticas or {}).get("Total", 0))
```

## Primera llamada

El cliente lee las credenciales de `ENROLAMIENTO_USUARIO` y `ENROLAMIENTO_APIKEY` si no se las pasa al crearlo
(`usuario`, `apikey`). Las lee en el primer pedido, no al importar el SDK ni al crear el cliente, y una sola vez: si
cambian después, cree otro cliente. En la API conviven dos RUT. El usuario es el RUT de su empresa, como proveedor de
software, el mismo con el que entra al portal del cliente; la APIKey es la «Llave de acceso» de **Mi cuenta › API**.
El RUT de cada llamada es el de la empresa cliente que usted certifica. No escriba la APIKey en el código ni la mande
al navegador.

```python
from enrolamiento import ClienteEnrolamiento, ErrorDeApi

# Lee ENROLAMIENTO_USUARIO y ENROLAMIENTO_APIKEY del entorno. Sin `ambiente`, ninguna operación que lo recibe sale.
cliente = ClienteEnrolamiento(ambiente=0)

# Una lectura de su cuenta, sin RUT ni `ambiente`: si responde, sus credenciales sirven.
estadisticas = cliente.certificaciones.v1.stats()
print("Certificaciones de su cuenta:", (estadisticas or {}).get("Total", 0))

try:
    certificacion = cliente.certificaciones.v1.consultar(rut="11111111-1")
    print("Estado:", (certificacion or {}).get("Estado", "sin estado"))
except ErrorDeApi as error:
    # Una empresa que todavía no se certifica con usted no tiene certificación: la API responde 404.
    if error.status != 404:
        raise
    print("Esa empresa no tiene certificación.")
```

`certificaciones.v1.stats()` no recibe RUT: es lo primero que conviene probar. `consultar` responde **404** cuando
la empresa todavía no tiene una certificación con su cuenta; no es una falla de sus credenciales ni del SDK. Cree la
certificación con `certificaciones.v2.crear` y vuelva a consultar. El ejemplo decide por `error.status` porque ese 404
no trae `codigo`, solo el mensaje; con cualquier otro error, decida por `codigo` (ver [Errores](#errores)).

El cliente tiene un método por operación de la API, agrupados como en la
[referencia](https://developers.enrolamiento.cl/docs/referencia/):

| Grupo | Métodos |
|---|---|
| `certificaciones.v1` | `actualizar`, `actualizar_casillas_intercambio`, `buscar`, `consultar`, `crear`, `declarar_cumplimiento`, `iniciar`, `reiniciar`, `stats` |
| `certificaciones.v2` | `actualizar`, `crear`, `iniciar` |
| `caf` | `anulacion_masiva_anular`, `anulacion_masiva_listar`, `anulados`, `anular`, `consulta`, `descargar`, `detalle_folios`, `detalle_folios_todos`, `estado_folios`, `listar`, `olvidar_memoria`, `reobtener`, `vencidos` |
| `certificados` | `descargar_e_cert`, `solicitar`, `validar` |
| `empresas` | `datos`, `permisos` |
| `portabilidad` | `estado`, `sesiones` |
| `respaldos` | `consultar`, `descargar`, `listar` |

### Parámetros

Cada método recibe los parámetros de la operación como argumentos con nombre, con los nombres de campo de la API sin
traducir (`rut`, `tipoDocumento`, `Data`, `Contrasenna`, `referencia_externa`). Un parámetro que va en una cabecera se
nombra por la cabecera, sin `X-` y en snake_case: `X-Consultar-Sii` es `consultar_sii`. Lo que usted no pasa no se
envía, y un parámetro en `None` tampoco (salvo dentro del cuerpo JSON, donde va como `null`). El argumento `opciones`,
también por nombre, cambia `timeout_ms`, `max_reintentos` y `cabeceras` solo para esa llamada.

**Una errata en un nombre** (`ambiete`, `tipodocumento`) nunca se envía: el SDK la detecta al llamar y lanza
`ErrorDeConfiguracion` con una sugerencia («¿quiso decir `ambiente`?»), sin llamar a la API. Antes de ejecutar, mypy
y pyright también la marcan, junto con un requerido que falta o un tipo equivocado: cada método declara sus parámetros
con un `TypedDict` (`**params: Unpack[CafDescargarParams]`) y el paquete trae `py.typed`, así que su editor los
autocompleta.

### Respuestas

Cada método devuelve el JSON de la respuesta 200 tal cual, como `dict` o `list` con los nombres del contrato
(`certificacion["Estado"]`, `cafs["Cafs"]`), o un texto, un entero o un booleano cuando la operación responde eso
(`caf.descargar` y `caf.reobtener` devuelven el XML del CAF en base64: decodifíquelo con `base64.b64decode`;
`certificados.validar`, `True`). Devuelve `None` si la respuesta 2xx no trae datos: vacía, o con solo un BOM al
comienzo y blanco de JSON. El cuerpo se lee siempre como UTF-8, diga lo que diga el `charset` de `Content-Type`: cada
secuencia de bytes que no es UTF-8 válido se lee como un U+FFFD (�), y lo mismo un escape `\uD800`–`\uDFFF` sin pareja
en un texto o una clave del JSON. `NaN` e `Infinity` no son JSON: una respuesta 2xx que los trae es un `ErrorDeApi`.

**Lea cada campo con `.get()`**, por ejemplo `(estadisticas or {}).get("Total", 0)`. Las formas de las respuestas
(`TypedDict` con `total=False`) describen lo que la API suele mandar, pero el contrato no marca ningún campo como
obligatorio, la API no envía algunos cuando son `null` y puede sumar otros: una clave nueva se lee igual.

Los enums del contrato llegan como el entero o el texto crudo, sin convertir: un valor nuevo de la API nunca lanza.
Para escribir y comparar, el paquete trae una clase de constantes por enum (`Ambiente.HOMOLOGACION`,
`EstadoCertificacion.COMPLETADA`, `Set.SET_BASICO`). Deje siempre una rama para un valor que no conozca.

## `ambiente`

**Advertencia:** una operación que recibe `ambiente` corre en **producción** del SII si `ambiente` falta o la API no
lo reconoce. Por eso el SDK:

- acepta solo el **entero** `0` (homologación) o `1` (producción), y lanza `ErrorDeConfiguracion` ante cualquier otro
  valor, sin enviar el pedido. El texto `"0"` (lo que devuelve `os.environ`), `0.0`, `False` y `True` también se
  rechazan (en Python, `True == 1`): convierta con `int(...)`;
- toma el `ambiente` de la llamada o, si falta, el del cliente;
- no envía sin `ambiente` ninguna de las 15 operaciones que lo reciben (las de `caf` salvo `olvidar_memoria`,
  `certificaciones.v1.actualizar_casillas_intercambio`, `certificados.validar` y `empresas.permisos`): lanza
  `ErrorDeConfiguracion`;
- rechaza una errata como `Ambiente` o `ambiete`, que de otro modo dejaría el pedido sin `ambiente`.

Defina `ambiente` en el cliente, siempre explícito: así ninguna llamada queda sin él. Cámbielo a producción solo
donde corresponde:

```python
import base64
import os
from pathlib import Path

from enrolamiento import Ambiente, ClienteEnrolamiento

cliente = ClienteEnrolamiento(ambiente=Ambiente.HOMOLOGACION)

# El certificado digital de la empresa, en base64, y su contraseña.
data = base64.b64encode(Path("certificado.pfx").read_bytes()).decode("ascii")
contrasenna = os.environ["CLAVE_DEL_PFX"]

# El de la llamada gana al del cliente.
cafs = cliente.caf.listar(
    rut="11111111-1", tipoDocumento=33, ambiente=Ambiente.PRODUCCION, Data=data, Contrasenna=contrasenna
)
for caf in (cafs or {}).get("Cafs") or []:
    print(caf.get("FolioInicial", "?"), "-", caf.get("FolioFinal", "?"))
```

Si lee `ambiente` de una variable de entorno, conviértalo:
`ClienteEnrolamiento(ambiente=int(os.environ["ENROLAMIENTO_AMBIENTE"]))`.

## Errores

Lo que lanza el SDK hereda de `EnrolamientoError`, que extiende `Exception`. Cuando la API respondió con un status que
no es 2xx, o con un 2xx con algo que no es JSON, el error hereda además de `ErrorDeApi`, con `status`, `codigo`,
`subcodigo`, `mensaje`, `reintentable`, `operacion`, `cabeceras` (un `dict` con los nombres en minúsculas), `cuerpo`
(el texto de la respuesta, leído como UTF-8) y `url_de_ayuda`, la dirección donde la guía explica ese `codigo`.

| Clase | Cuándo |
|---|---|
| `ErrorDeNegocio` | La API rechazó el pedido, con código o sin él. También cualquier respuesta que no calza en las demás familias, como un 403 con la página HTML de un firewall. |
| `ErrorDeAutenticacion` | HTTP 401: credenciales inválidas o ausentes. |
| `ErrorDeLimite` | HTTP 409 sin `X-Codigo-Error`: se excedió el límite de pedidos. El pedido no se ejecutó. `reintentar_en_ms` dice cuánto esperar. |
| `ErrorDeTiempoAgotado` | HTTP 504 sin `X-Codigo-Error`: la capa de entrada cortó a los 60 segundos. El pedido puede seguir en curso. |
| `ErrorDeFramework` | Cuerpo JSON con `Message`: ruta, verbo o parámetro inválido, o una excepción no controlada. |
| `ErrorDeApi` | La API respondió 2xx con algo que no es JSON (por ejemplo, la página HTML del SII). La operación pudo realizarse: verifique su resultado antes de repetirla. El SDK no la reintenta. Un 2xx sin datos no es error: el método devuelve `None`. |
| `ErrorDeConexion` | No llegó respuesta: la conexión falló o venció `timeout_ms` (`tiempo_agotado` es `True`). El mensaje dice si la API pudo recibir el pedido. También si no se pudo verificar el certificado TLS de la API: el mensaje dice cómo arreglarlo (ver [Compatibilidad](#compatibilidad)). |
| `ErrorDeConfiguracion` | El SDK no pudo armar el pedido y no llamó a la API: faltan credenciales o un parámetro requerido, falta `ambiente` o no es el entero 0 ni 1, un nombre que la operación no recibe, una opción fuera de rango, un texto que no se puede codificar en UTF-8. También si falta el secreto de los webhooks. |
| `ErrorDeFirma` | Un webhook no pasó la verificación. |

**Decida por `codigo`, nunca por el status HTTP ni por el texto del mensaje.** Los rechazos de negocio llegan casi
siempre como HTTP 500, también los que no son fallas, y el mensaje puede cambiar. La acción que corresponde a cada
código está en la guía [Errores y reintentos](https://developers.enrolamiento.cl/docs/errores-y-reintentos/).
Ningún mensaje del SDK copia el valor de un parámetro de texto, la APIKey ni la `url_base`, y ningún error trae otra
excepción encadenada (`__cause__` y `__context__` son `None`).

```python
from enrolamiento import ClienteEnrolamiento, ErrorDeConexion, ErrorDeNegocio

cliente = ClienteEnrolamiento(ambiente=0)

try:
    cliente.certificaciones.v1.iniciar(rut="11111111-1")
except ErrorDeNegocio as error:
    if error.codigo != "CERT_EXPIRADO":
        raise
    # El certificado está vencido: pida uno vigente a la empresa.
except ErrorDeConexion as error:
    if not error.tiempo_agotado:
        raise
    # Sin respuesta: el pedido puede haberse ejecutado. Consulte antes de repetirlo.
```

Las clases de error se distinguen por herencia: atrape primero la más específica. `ErrorDeNegocio`,
`ErrorDeAutenticacion`, `ErrorDeLimite`, `ErrorDeTiempoAgotado` y `ErrorDeFramework` son `ErrorDeApi`;
`ErrorDeConexion`, `ErrorDeConfiguracion` y `ErrorDeFirma` no lo son. Un `except EnrolamientoError` atrapa todo lo que
lanza el SDK.

## Reintentos

El SDK reintenta solo, con espera exponencial, lo que el contrato de la API dice que se puede repetir sin riesgo.
La decisión es por operación: cada una declara en el contrato si es idempotente y qué códigos se reintentan.

- **Sin respuesta** (`ErrorDeConexion` por una falla de red o por `timeout_ms`) **o HTTP 504 sin
  `X-Codigo-Error`**: se reintenta solo si la operación es idempotente, porque el primer intento pudo ejecutarse.
- **Un error con código**: se reintenta si la operación lo lista entre los automáticos, respetando `Retry-After`.
  Un código que la operación no lista se reintenta solo si `X-Reintentable` es `si` y la operación es idempotente.
- **Un status que la operación lista entre los automáticos**, como el 429, se reintenta también, respetando
  `Retry-After`, aunque la operación no sea idempotente: el 429 de `caf.descargar` (`CAF_REQUEST_IN_PROGRESS`, otra
  solicitud de folios en curso para el mismo RUT y tipo) dice que ese pedido no se ejecutó.
- **El límite de pedidos** (HTTP 409 sin código): no se reintenta por omisión. La API pide esperar 60 segundos y
  el SDK le suma hasta 10 al azar; eso supera `espera_maxima_ms`. Con `espera_maxima_ms=70000` sí se reintenta.

`max_reintentos` (por omisión 2, de 0 a 10) y `timeout_ms` (por omisión 65000, por intento) valen en el cliente y en
cada llamada; `espera_maxima_ms` (por omisión 30000), solo en el cliente. Los tiempos son enteros, en milisegundos.
Mientras espera para reintentar, el SDK duerme el hilo que llamó (`time.sleep`).

```python
from enrolamiento import ClienteEnrolamiento

cliente = ClienteEnrolamiento(
    ambiente=0,
    max_reintentos=2,  # de 0 a 10; con 0 no reintenta nada
    espera_maxima_ms=30000,  # un error que pide esperar más se lanza sin reintentar
    timeout_ms=65000,  # cada intento, de punta a punta
)

# En una llamada: sin reintentos y con otro tope de tiempo.
certificacion = cliente.certificaciones.v1.consultar(
    rut="11111111-1", opciones={"max_reintentos": 0, "timeout_ms": 20000}
)
```

`timeout_ms` es el tope **total** de cada intento: conectar, enviar y leer la respuesta completa. Un servidor que manda
la respuesta de a un byte no lo estira. La resolución del nombre (DNS) queda fuera del tope: la biblioteca estándar no
la puede interrumpir.

## `caf.descargar` no se repite

`caf.descargar` timbra folios en el SII. Tras una falla de red, un `timeout_ms` vencido o un 504 sin código, el SDK no
la repite, porque el primer intento pudo timbrar un CAF; y usted tampoco debe repetirla a ciegas. Una operación puede
esperar hasta 65 segundos por intento, más los reintentos y sus esperas, y las que hablan con el SII suelen tardar
decenas de segundos: córralas desde una cola (Celery, RQ, Dramatiq) o un cron, no dentro del request de una página,
donde gunicorn (`--timeout`, 30 segundos por omisión), uWSGI (`harakiri`) o el proxy de adelante pueden cortarlas.

Un `caf.descargar()` queda en duda si se cortó sin respuesta (`ErrorDeConexion`), si la capa de entrada respondió 504
sin código (`ErrorDeTiempoAgotado`), si la API respondió 2xx con algo que no es JSON (un `ErrorDeApi` con `status`
menor que 300; por ejemplo, la página HTML del SII) o si llegó un 2xx vacío. Entonces:

1. Anote una revisión pendiente, con la hora y el `FolioInicial` de su último CAF (0 si no tenía ninguno). Guárdela
   por RUT, tipo de documento y `ambiente`: `caf.reobtener` responde por esos tres.
2. En una corrida posterior, pasados más de 5 minutos (el pedido en duda pudo quedar en cola tras el control de
   concurrencia y después en el SII), llame a `caf.reobtener()` sin `folioInicial` y con `descargarCafAntiguos=True`.
   Devuelve el último CAF timbrado, en base64, sin timbrar otro.
3. Decodifíquelo y compare su `FolioInicial` (el `<D>` de `<RNG>`) con el que anotó. Si es mayor, es el CAF del
   pedido en duda: guárdelo. Si no, el pedido no timbró nada: ahí sí puede volver a descargar.
4. Si la respuesta no se puede leer, o viene vacía cuando usted ya tenía un CAF, no cuadra: no descargue y revise a
   mano. El ejemplo lanza una excepción para que su cron o su cola lo informen.

El ejemplo guarda las revisiones y los CAF en memoria, para que se lea de corrido: reemplace `Almacen` por su base de
datos.

```python
# descargar_caf.py: lo corre un cron o un worker de la cola cada pocos minutos, fuera del request web.
import base64
import binascii
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from enrolamiento import ClienteEnrolamiento, ErrorDeApi, ErrorDeConexion, ErrorDeTiempoAgotado

Clave = tuple[str, int, int]  # (rut, tipoDocumento, ambiente): caf.reobtener responde por esos tres.


@dataclass
class Revision:
    desde: float
    ultimo_folio: int


@dataclass
class Almacen:
    """En memoria, para el ejemplo: use su base de datos. guardar_caf debe ser idempotente (clave única por RUT, tipo,
    ambiente y FolioInicial): la revisión puede recibir otra vez un CAF que ya guardó."""

    revisiones: dict[Clave, Revision] = field(default_factory=dict)
    cafs: dict[Clave, dict[int, str]] = field(default_factory=dict)

    def ultimo_folio_inicial(self, clave: Clave) -> int:
        return max(self.cafs.get(clave, {}), default=0)

    def guardar_caf(self, clave: Clave, caf: str) -> None:
        self.cafs.setdefault(clave, {})[folio_inicial(caf) or 0] = caf


def folio_inicial(caf: str | None) -> int | None:
    """El FolioInicial de un CAF en base64, como lo devuelve la API: 0 si está vacío, None si no se puede leer."""
    if not caf:
        return 0
    try:
        xml = base64.b64decode(caf, validate=True).decode("utf-8", "replace")
    except binascii.Error:
        return None
    rango = re.search(r"<RNG>\s*<D>([0-9]+)</D>", xml, re.ASCII)
    return int(rango.group(1)) if rango else None


def descargar_caf(
    cliente: ClienteEnrolamiento, almacen: Almacen, clave: Clave, cantidad: int, certificado: dict[str, str]
) -> None:
    rut, tipo, ambiente = clave
    revision = almacen.revisiones.get(clave)
    if revision is not None:
        if time.time() - revision.desde <= 300:
            return  # El pedido en duda puede seguir en cola o en el SII: la próxima corrida revisa.
        # Sin descargarCafAntiguos, un último CAF de más de 3 meses daría UNKNOWN_ERROR_CAF.
        anterior = cliente.caf.reobtener(
            rut=rut,
            tipoDocumento=tipo,
            ambiente=ambiente,
            descargarCafAntiguos=True,
            Data=certificado["Data"],
            Contrasenna=certificado["Contrasenna"],
        )
        folio = folio_inicial(anterior)
        if folio is None or (folio == 0 and revision.ultimo_folio > 0):
            # Lance, no salga en silencio: así su cron o su cola lo informan.
            raise RuntimeError("Revisión de CAF pendiente sin resolver: revísela a mano antes de volver a descargar.")
        if folio > revision.ultimo_folio and anterior:
            almacen.guardar_caf(clave, anterior)  # Es el CAF del pedido en duda. Primero guardarlo, después borrar.
            del almacen.revisiones[clave]
            return
        # No hay uno nuevo: el pedido en duda no timbró nada. Ahora sí se puede volver a descargar.
        del almacen.revisiones[clave]

    nuevo: str | None
    try:
        nuevo = cliente.caf.descargar(
            rut=rut,
            tipoDocumento=tipo,
            ambiente=ambiente,
            cantidad=cantidad,
            Data=certificado["Data"],
            Contrasenna=certificado["Contrasenna"],
        )
    except (ErrorDeConexion, ErrorDeTiempoAgotado):
        nuevo = None  # Sin respuesta: en duda.
    except ErrorDeApi as error:
        if type(error) is not ErrorDeApi or error.status >= 300:
            raise  # Un rechazo: decida por error.codigo.
        nuevo = None  # La API respondió 2xx con algo que no es JSON: también en duda.
    # En duda, o un 2xx vacío: no lo repita; la próxima corrida revisa.
    if not nuevo:
        almacen.revisiones[clave] = Revision(desde=time.time(), ultimo_folio=almacen.ultimo_folio_inicial(clave))
        return
    almacen.guardar_caf(clave, nuevo)


almacen = Almacen()
certificado = {
    "Data": base64.b64encode(Path("certificado.pfx").read_bytes()).decode("ascii"),
    "Contrasenna": os.environ["CLAVE_DEL_PFX"],
}
descargar_caf(ClienteEnrolamiento(), almacen, ("11111111-1", 33, 0), 100, certificado)
```

Si `caf.reobtener` falla, la excepción sale del script y la revisión sigue pendiente: no repita la descarga. Si
`UNKNOWN_ERROR_CAF` sigue aun con `descargarCafAntiguos`, revise a mano con `caf.listar` o escriba a soporte.

## Webhooks

`webhooks.verificar(cuerpo_crudo, cabeceras)` comprueba la firma de una entrega con el secreto de
`ENROLAMIENTO_WEBHOOK_SECRETO` (**Mi cuenta › Webhooks**), leído en cada llamada, o con el de `secreto=`, y devuelve su
evento como `dict`; si no pasa, lanza `ErrorDeFirma`. Use el cuerpo crudo, tal como llegó (`bytes`), nunca uno ya
decodificado: la firma cubre sus bytes exactos. Responda con un 2xx en menos de 10 segundos y deduplique por
`evento["id"]`. La API puede sumar eventos: responda con un 2xx también a un `evento` que no conozca. Los eventos y sus
campos están en la guía [Webhooks](https://developers.enrolamiento.cl/docs/webhooks/).

`cabeceras` acepta, sin distinguir mayúsculas, `request.headers` de Django, Flask o FastAPI, `request.META` de Django
o un `dict`.

### Django

`request.body` es el cuerpo crudo. La vista va sin la protección CSRF (`csrf_exempt`): la entrega no viene de un
formulario suyo, y sin excluirla Django responde **403** y el evento nunca llega al SDK.

```python
# webhooks/views.py
from django.http import HttpRequest, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from enrolamiento import ErrorDeFirma, webhooks


@csrf_exempt
@require_POST
def webhook_enrolamiento(request: HttpRequest) -> HttpResponse:
    try:
        # Lee el secreto de ENROLAMIENTO_WEBHOOK_SECRETO.
        evento = webhooks.verificar(request.body, request.headers)
    except ErrorDeFirma:
        return HttpResponse(status=401)
    if evento["evento"] == "certificacion.finalizada":
        pass  # Deduplique por evento["id"] y procese el aviso en una cola; evento["rut"] es la empresa.
    return HttpResponse(status=204)
```

### Flask

`request.get_data()` es el cuerpo crudo. No lea antes `request.form` ni `request.json`.

```python
from flask import Flask, request

from enrolamiento import ErrorDeFirma, webhooks

app = Flask(__name__)


@app.post("/webhooks/enrolamiento")
def webhook_enrolamiento() -> tuple[str, int]:
    try:
        evento = webhooks.verificar(request.get_data(), request.headers)
    except ErrorDeFirma:
        return "", 401
    # Deduplique por evento["id"] y procese el aviso en una cola, para responder rápido.
    print("Webhook recibido:", evento["evento"])
    return "", 204
```

### FastAPI

`await request.body()` es el cuerpo crudo. Reciba el `Request` y no un modelo de pydantic: un modelo ya viene parseado
y no se puede volver a serializar con los mismos bytes.

```python
from fastapi import FastAPI, Request, Response

from enrolamiento import ErrorDeFirma, webhooks

app = FastAPI()


@app.post("/webhooks/enrolamiento", status_code=204)
async def webhook_enrolamiento(request: Request) -> Response:
    try:
        evento = webhooks.verificar(await request.body(), request.headers)
    except ErrorDeFirma:
        return Response(status_code=401)
    # Deduplique por evento["id"] y procese el aviso en una tarea aparte, para responder rápido.
    print("Webhook recibido:", evento["evento"])
    return Response(status_code=204)
```

### Probar su receptor

`webhooks.firmar(cuerpo, secreto)` firma un cuerpo como lo hace la API y devuelve las dos cabeceras que `verificar`
exige (`X-Enrolamiento-Fecha` y `X-Enrolamiento-Firma`):

```python
import json

from enrolamiento import webhooks

cuerpo = json.dumps({"id": "evt_1", "evento": "certificacion.finalizada", "rut": "11111111-1"}).encode()
cabeceras = webhooks.firmar(cuerpo, "secreto-de-prueba")

evento = webhooks.verificar(cuerpo, cabeceras, secreto="secreto-de-prueba")
assert evento["evento"] == "certificacion.finalizada"
```

## Otro transporte

Por omisión, el SDK usa `urllib.request`, con una conexión nueva por pedido. Verifica siempre el certificado TLS de la
API (no hay opción para apagarlo), no sigue redirecciones (así `Authorization` nunca viaja a otro host) y respeta los
proxies del entorno (abajo).

Si prefiere su propio cliente HTTP (para reutilizar conexiones, o porque ya configuró ahí proxies o certificados),
pase un objeto con el método `enviar` de `enrolamiento.transporte.Transporte` en la opción `transporte`. Las recetas
para `requests`, `httpx2` y `httpx`, y lo que el SDK espera de un transporte, están en
[docs/recetas.md](https://github.com/enrolamiento/enrolamiento-python/blob/main/docs/recetas.md). Los reintentos, los
errores y el tope de cada intento siguen siendo del SDK.

<!-- readme: no se ejecuta: TransporteRequests es la receta de docs/recetas.md, copiada en su proyecto, y necesita requests -->
```python
from enrolamiento import ClienteEnrolamiento

from mi_erp.transporte import TransporteRequests  # la receta de docs/recetas.md, copiada en su proyecto

cliente = ClienteEnrolamiento(ambiente=0, transporte=TransporteRequests())
```

### Proxies

El transporte por omisión usa el proxy de `HTTPS_PROXY` (o `https_proxy`) y respeta `NO_PROXY`, como `urllib`. La
conexión con la API sigue cifrada de punta a punta a través del proxy. Si el proxy inspecciona TLS, agregue su
certificado raíz al almacén del sistema: el SDK usa el de Python (`ssl.create_default_context()`).

<!-- readme: no se ejecuta: es la configuración del entorno, en la consola -->
```sh
export HTTPS_PROXY=http://proxy.interno:3128
export NO_PROXY=localhost,127.0.0.1
```

## Probar su integración

Para probar su propio código sin red, pase un transporte falso en `transporte`: recibe cada pedido armado (método, URL,
cabeceras y cuerpo) y devuelve la respuesta que usted quiera. Con `max_reintentos=0`, una llamada es un solo pedido.

```python
from collections.abc import Sequence

import pytest

from enrolamiento import ClienteEnrolamiento, ErrorDeNegocio
from enrolamiento.transporte import Respuesta


class TransporteFalso:
    def __init__(self, respuesta: Respuesta) -> None:
        self.respuesta = respuesta
        self.pedidos: list[tuple[str, str]] = []

    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        self.pedidos.append((metodo, url))
        return self.respuesta


def test_un_certificado_vencido_llega_como_error_de_negocio() -> None:
    # Lo que respondería la API: un rechazo de negocio, con su código.
    transporte = TransporteFalso(
        Respuesta(500, {"x-codigo-error": "CERT_EXPIRADO"}, "CERT_EXPIRADO:El certificado está vencido.".encode())
    )
    cliente = ClienteEnrolamiento(
        usuario="11111111-1", apikey="de-prueba", ambiente=0, max_reintentos=0, transporte=transporte
    )

    with pytest.raises(ErrorDeNegocio) as error:
        cliente.certificaciones.v1.iniciar(rut="11111111-1")

    assert error.value.codigo == "CERT_EXPIRADO"
    assert transporte.pedidos == [("POST", "https://api.enrolamiento.cl/v1/certificaciones/11111111-1/iniciar")]
```

Use el **sandbox** (`URL_DEL_SANDBOX`, con el usuario `11111111-1` y cualquier APIKey; ver
[Probar sin cuenta](#probar-sin-cuenta)) para recorrer las operaciones de punta a punta, por la red, al desarrollar o
en una prueba de integración: responde los ejemplos del contrato, sin estado, y no toca el SII ni simula sus errores.
Para probar cómo reacciona su código ante un error, use el transporte falso.

## Hilos, procesos y logs

**Un cliente se comparte entre hilos.** Cree uno por proceso y reutilícelo (en un servidor web, uno a nivel de módulo
o en la configuración de su aplicación): no guarda estado de un pedido a otro, y lo que crea en el primer pedido (el
transporte y las credenciales del entorno) lo crea una sola vez, bajo un candado.

```python
from concurrent.futures import ThreadPoolExecutor

from enrolamiento import ClienteEnrolamiento

cliente = ClienteEnrolamiento(ambiente=0)
ruts = ["11111111-1", "22222222-2", "33333333-3"]

with ThreadPoolExecutor(max_workers=3) as hilos:
    certificaciones = list(hilos.map(lambda rut: cliente.certificaciones.v1.consultar(rut=rut), ruts))
```

**El cliente no se copia ni se serializa** (`pickle`, `copy`): lanza `ErrorDeConfiguracion`. No lo pase a otro
proceso ni lo guarde en los argumentos de una tarea de Celery o RQ; créelo dentro del worker.

**El SDK no escribe logs**, ni en `logging` ni en la salida estándar: así ningún secreto llega a sus registros por su
cuenta. Si usted registra los errores, `operacion`, `status` y `codigo` alcanzan para saber qué pasó.

## Lo que el SDK cuida de sus secretos, y lo que no

La APIKey, la `Contrasenna` y el PFX (`Data`) de un certificado, y el valor de cualquier parámetro de texto, no
aparecen en el mensaje de un error, en el `repr` del cliente ni de un error, en `vars()`, `pickle` o `copy`, ni en las
variables locales de los marcos **del SDK** que quedan en la traza de un error. Ningún error del SDK trae encadenada la
excepción que lo causó (de `urllib` o de su transporte), con sus marcos y sus variables.

Lo que **no** se promete: mientras dura un pedido, la cabecera `Authorization` vive en variables internas de
`urllib.request` y `http.client`, de la biblioteca estándar. Si algo captura las variables locales de esos marcos en
ese momento, puede verla: por ejemplo, una interrupción (`KeyboardInterrupt`, una señal) en medio de un pedido, cuya
traza pasa por ellos, vista con un capturador de variables locales (Sentry con `include_local_variables`,
`rich.traceback` con `show_locals=True`, `pytest --showlocals`). Con un transporte propio, lo mismo vale para los
marcos de su cliente HTTP.

## Compatibilidad

- **Python 3.11 a 3.15** (CPython). La integración continua prueba 3.11, 3.12, 3.13, 3.14 y 3.15 en Linux, 3.11 y
  3.15 en Windows, y 3.15 sin GIL (3.15t) como informativa. Sin dependencias de runtime.
- **macOS con el Python de python.org:** si no se instalaron los certificados, Python no puede verificar el
  certificado TLS de la API y el SDK lanza `ErrorDeConexion` sin enviar el pedido. Ejecute «Install
  Certificates.command», en la carpeta de su versión de Python dentro de Aplicaciones.
- **Tipos:** el paquete trae `py.typed`; mypy y pyright en modo estricto lo aceptan.

## Versión

El SDK se genera del contrato OpenAPI publicado en https://developers.enrolamiento.cl/openapi.json. `VERSION` es la
versión del SDK y `VERSION_DEL_CONTRATO`, la del contrato del que se generó:

```python
from enrolamiento import VERSION, VERSION_DEL_CONTRATO

print(f"enrolamiento-python {VERSION}, contrato {VERSION_DEL_CONTRATO}")
```

Cada pedido lleva `User-Agent: enrolamiento-python/<VERSION>`. Si usted agrega su propio `User-Agent` en `cabeceras`,
va detrás del del SDK (`enrolamiento-python/<VERSION> mi-erp/2.3`): así el tráfico dice qué SDK y qué aplicación
llaman. Los cambios de cada versión están en el
[CHANGELOG](https://github.com/enrolamiento/enrolamiento-python/blob/main/CHANGELOG.md). La documentación de la API,
con la referencia de cada operación y las guías, está en https://developers.enrolamiento.cl.

## Soporte

- **Dudas de integración:** en las [Discussions](https://github.com/orgs/enrolamiento/discussions) de la organización.
- **Un error del SDK:** abra un [issue](https://github.com/enrolamiento/enrolamiento-python/issues) con la versión del
  SDK (`enrolamiento.VERSION`), la de Python, la operación y el código de error.
- **Algo de su cuenta** (credenciales, cobros, una certificación o una empresa en particular): soporte@enrolamiento.cl.
- **Una vulnerabilidad:** repórtela en privado, como dice la
  [política de seguridad](https://github.com/enrolamiento/enrolamiento-python/blob/main/SECURITY.md).

Los issues y las discusiones son públicos: no pegue su APIKey, certificados ni RUT de clientes.

## Desarrollo

Cómo correr las pruebas, regenerar el código desde el contrato, los vectores de conformidad, la mutación y las doce
decisiones de diseño: [CONTRIBUTING.md](https://github.com/enrolamiento/enrolamiento-python/blob/main/CONTRIBUTING.md).
Cómo se publica una versión:
[RELEASING.md](https://github.com/enrolamiento/enrolamiento-python/blob/main/RELEASING.md).

## Licencia

MIT. Ver [LICENSE](https://github.com/enrolamiento/enrolamiento-python/blob/main/LICENSE).
