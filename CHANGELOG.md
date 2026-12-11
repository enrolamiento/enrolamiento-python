# Registro de cambios

Todos los cambios relevantes de este paquete se anotan aquí. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen
[Versionado Semántico](https://semver.org/lang/es/).

## Sin publicar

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
