# Registro de cambios

Todos los cambios relevantes de este paquete se anotan aquí. El formato sigue
[Keep a Changelog](https://keepachangelog.com/es-ES/1.1.0/) y las versiones siguen
[Versionado Semántico](https://semver.org/lang/es/).

## Sin publicar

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
