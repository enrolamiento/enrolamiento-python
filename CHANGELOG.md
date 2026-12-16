# Registro de cambios

Todos los cambios relevantes de este paquete se anotan aquí. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen
[Versionado Semántico](https://semver.org/lang/es/).

## Sin publicar

## 0.4.0 - 2026-12-16

Generada de la versión **1.23.0** del contrato OpenAPI de la API de Enrolamiento (la 0.3.1, de la 1.21.1). Incluye
también el texto de la 1.21.2. Los mismos métodos, tipos y parámetros que la 0.3.1.

### Agregado

- El código `AUT_TIPO_DOCUMENTO_DENEGADO` de `caf.descargar` (contrato 1.23.0): el SII no tiene habilitado ese tipo
  de documento para la empresa. Llega como `ErrorDeNegocio`, con `reintentable` en `"no"`: no lo repita, la empresa
  tiene que revisarlo en el SII. Hasta la API anterior, ese caso llegaba como `UKN`.

### Cambiado

- `caf.anulacion_masiva_anular` (contrato 1.23.0): cuando falla la conexión con el SII, llega el código de esa falla
  (`CNX_HTTP_ERROR_CLOSED`, `CNX_HTTP_ERROR_TIMEOUT`, `CNX_HTTP_ERROR_SSLTLS`, `CNX_HTTP_ERROR_REMOTE` o
  `CNX_HTTP_ERROR_500`), con `reintentable` en `"si"`, en vez de `UKN`. El SDK **no lo reintenta solo**, porque la
  anulación es irreversible y pudo haberse hecho antes del corte: vuelva a listar los folios con
  `caf.anulacion_masiva_listar` antes de repetirla.
- El contrato dice ahora el origen de cada código de error (plataforma, SII, cliente o indeterminado), en la guía de
  errores de la documentación (contrato 1.22.0). No viaja en la respuesta ni cambia el SDK.

## 0.3.1 - 2026-12-13

Generada de la versión **1.21.1** del contrato OpenAPI de la API de Enrolamiento (la 0.3.0, de la 1.21.0). Sin
cambios en la API del SDK: el contrato cambia solo en su documentación.

### Cambiado

- `VERSION_DEL_CONTRATO` es `"1.21.1"`.
- El parámetro `rut` de `portabilidad.estado` (`portabilidad_v1_estado`) trae un ejemplo en el contrato
  (`11111111-1`), y los ejemplos de código de esa operación lo pasan. Ojo: el contrato lo sigue declarando opcional,
  y el SDK también, pero la operación lo exige: sin `rut`, o con un RUT inválido, la API responde el 500
  `ERROR_GENERAL` («El RUT no puede ser nulo.»). Páselo siempre.

  ```python
  estado = cliente.portabilidad.estado(rut="11111111-1")
  ```

## 0.3.0 - 2026-12-13

Generada de la versión **1.21.0** del contrato OpenAPI de la API de Enrolamiento (la 0.2.0, de la 1.20.0).

### Agregado

- `portabilidad.estado(rut=...)` (`portabilidad_v1_estado`, contrato 1.21.0): en qué va la portabilidad de una
  empresa, lo mismo que le muestra el widget, con o sin el widget abierto. Devuelve `paso`, `pantalla`, `etapas`,
  `accion`, `avance` (los documentos copiados desde el SII mientras `pantalla` es `respaldando`), `finalizada`,
  `resolucion`, `resumen`, `siguiente_consulta_en` y `actualizado`. Solo lee: se repite sola tras una falla de red,
  como las demás lecturas. Vuelva a consultar después de los segundos de `siguiente_consulta_en`; en `0`, no hace
  falta. Un RUT que su cuenta no tiene en portabilidad responde el estado inicial, no un error. La confirmación sigue
  siendo el webhook (`certificacion.finalizada`, `respaldo.finalizado`): esta lectura es para mostrar el avance.

  ```python
  estado = cliente.portabilidad.estado(rut="11111111-1")
  ```

## 0.2.0 - 2026-12-11

Generada de la versión **1.20.0** del contrato OpenAPI de la API de Enrolamiento (la 0.1.0, de la 1.19.0).

### Agregado

- El código `SII_TIMBRAJE_NO_DISPONIBLE` de `caf.descargar` (contrato 1.20.0): el SII no pudo completar la solicitud
  de timbraje, con su página «No ha sido posible completar su solicitud. Inténtelo más tarde» o con la página de la
  solicitud incompleta. Llega como `ErrorDeNegocio` con su `codigo` y `reintentable` en `"si"`. El SDK no lo
  reintenta solo, porque `caf.descargar` nunca se repite sin que usted lo decida: espere los segundos de
  `Retry-After` (en `cabeceras`) y repita, con espera creciente. El mensaje trae el código que el SII pide informar a
  su Mesa de Ayuda, si la página lo trae. Hasta la API anterior, ese caso llegaba como `UKN`.
- El código `AUT_FOLIOS_SUFICIENTES` de `caf.descargar` (contrato 1.20.0): el SII no autoriza timbrar más folios de
  ese tipo porque la empresa tiene folios suficientes sin usar. Llega como `ErrorDeNegocio`, con `reintentable` en
  `"no"`: no lo repita. Hasta la API anterior, ese caso llegaba como `AUT_DOCTYPE_NOT_AUTHORIZED`.

## 0.1.0 - 2026-12-10

Primera versión del SDK oficial de Python para la API de Enrolamiento, conforme a las pautas comunes de los SDK y a
los vectores `vectors-v4` de [sdk-conformance](https://github.com/enrolamiento/sdk-conformance).

- `ClienteEnrolamiento` con las 34 operaciones del contrato 1.19.0 (`VERSION_DEL_CONTRATO`), generadas desde el
  catálogo compartido: grupos como atributos (`cliente.caf.descargar(...)`), parámetros con el nombre del contrato
  como argumentos con nombre y tipos para mypy y pyright.
- Sin dependencias: el transporte por omisión usa `urllib` (sin seguir redirecciones, con un tope de tiempo total por
  intento y respetando `HTTPS_PROXY` y `NO_PROXY`), y se puede usar otro cliente HTTP con el contrato de
  `enrolamiento.transporte` (recetas para `requests`, `httpx2` y `httpx`).
- Errores con la jerarquía común (`ErrorDeApi` y sus subclases, `ErrorDeConexion`, `ErrorDeConfiguracion`,
  `ErrorDeFirma`), reintentos según el contrato, y `caf.descargar` que nunca se repite si la API pudo recibir el
  pedido.
- `webhooks.verificar` y `webhooks.firmar`, con ejemplos para Django, Flask y FastAPI.
- Python 3.11 a 3.15; el cliente se puede compartir entre hilos.
