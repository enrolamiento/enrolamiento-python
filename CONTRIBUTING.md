# Desarrollo

Cómo trabajar en este repositorio. Requiere [uv](https://docs.astral.sh/uv/) 0.13 (`[tool.uv] required-version`),
que instala Python y las herramientas de `uv.lock`. Node 22 solo hace falta para Prism, en el humo (abajo).

```sh
export ENROLAMIENTO_VECTORES=~/sdk-conformance/vectors   # ver «Los vectores de conformidad»
uv sync                                                  # las herramientas de desarrollo, de uv.lock
uv run ruff check && uv run ruff format --check          # estilo (pyproject.toml, [tool.ruff])
uv run mypy && uv run pyright                            # tipos, los dos en modo estricto
uv run coverage run -m pytest && uv run coverage report  # las pruebas, con cobertura mínima de 97 %
uv run python tools/generate.py --check                  # el código generado coincide con el contrato
```

Es lo mismo que corre la integración continua, en ese orden (`.github/workflows/verify.yml`). pytest corre con
`filterwarnings = error` y `xfail_strict`: una advertencia es una falla, y una prueba `xfail` que empieza a pasar
también. Cero pruebas descubiertas es un error (pytest sale con 5). Sin `ENROLAMIENTO_VECTORES`, las pruebas de
`tests/conformance/` **fallan**, no se saltan.

Para una sola prueba: `uv run pytest tests/test_reintentos.py -k retry_after`. Para otra versión de Python:
`uv run --python 3.11 pytest`. La integración continua (`.github/workflows/ci.yml`) corre 3.11, 3.12, 3.13, 3.14 y
3.15 en Linux, 3.11 y 3.15 en Windows, y 3.15t (sin GIL) como informativa; solo use sintaxis y biblioteca estándar de
Python 3.11 en `src/`, `tools/` y `tests/`.

## Las reglas del código

- **Ningún error del SDK se lanza dentro de un `except`**, ni con `raise … from e` ni con `from None`: lo ajeno se
  atrapa, se anota y se lanza afuera. Así `__cause__` y `__context__` quedan en `None` y la traza no arrastra los
  marcos (con sus variables) de `urllib` o del transporte. `tests/test_sin_secretos.py` lo comprueba error por error.
- **Ningún mensaje copia** el valor de un parámetro de texto, la APIKey ni la `url_base`: dice su tipo y su largo
  (`validacion.describir`).
- **Blanco, dígitos y mayúsculas solo en ASCII**: nunca `strip()` sin argumentos, `isdigit()`, `lower()` ni `int()`
  sobre un texto que no se revisó, que aceptan Unicode; use `_nucleo/blanco.py` (`recortar`, `minusculas_ascii`) y
  regex con `re.ASCII`.
- **Sin logs** y sin dependencias de runtime.

## El código generado

`src/enrolamiento/_generated/` lo escribe `tools/generate.py` a partir de `contract/openapi.json`: los grupos y sus
métodos (`grupos.py`), los `TypedDict` de los parámetros (`opciones.py`) y de las respuestas (`tipos.py`), las clases
de constantes de los enums (`enums.py`) y el catálogo de operaciones (`operaciones.py`), con `VERSION_DEL_CONTRATO`.
No se edita a mano.

```sh
cp ../enrolamiento-api/openapi.json contract/openapi.json   # el contrato nuevo, desde donde lo publique la API
uv run python tools/generate.py                             # reescribe src/enrolamiento/_generated/
uv run python tools/generate.py --check                     # sale con 1 si regenerar daría diff
```

El generador falla si un nombre de grupo o de método choca con una palabra reservada o un miembro del cliente, o si
un parámetro no es un identificador válido (`tests/test_generador.py`). Tras regenerar, actualice la foto de la API
pública (abajo) y anote el cambio en `CHANGELOG.md`.

## La API pública

`tests/api_publica.txt` es la foto de todo lo que el SDK promete: los nombres de `__all__` de `enrolamiento`,
`enrolamiento.webhooks` y `enrolamiento.transporte`, la firma de cada función y método, los campos de cada error, los
grupos del cliente con sus métodos y los `TypedDict` de los parámetros. La escribe `tools/api_publica.py`, con un
formato que no cambia entre versiones de Python. `tests/test_api_publica.py` falla si la foto no coincide con el
código:

```sh
uv run python tools/api_publica.py               # imprime la foto
uv run python tools/api_publica.py --check       # sale con 1 si no coincide con tests/api_publica.txt
uv run python tools/api_publica.py --actualizar  # la reescribe
```

Un cambio en la foto es un cambio en la API pública: revise el diff antes de commitearlo y anótelo en el
`CHANGELOG.md` (quitar o cambiar algo es incompatible). El mismo archivo de pruebas tiene las **pruebas de tipos
negativas**: un programa que usa bien el cliente, las opciones, los errores, los webhooks y el transporte, que mypy y
pyright aceptan sin errores, y uno con cada uso equivocado en su línea (`# mal`), que los dos tienen que rechazar,
línea por línea. Las del código generado están en `tests/test_generador.py`.

## Los bloques del README

`tests/test_readme.py` ejecuta cada bloque `` ```python `` del README en una carpeta temporal, sin red: el transporte
por omisión se cambia por uno que responde el ejemplo 200 del contrato de la operación pedida (un 404 si la ruta no es
del contrato), y Django, Flask y FastAPI se reemplazan por módulos de mentira (el SDK no depende de ellos). Llama a
las funciones `test_*` que define un bloque y, si define `webhook_enrolamiento`, le manda una entrega firmada (espera
204) y dos que no lo están (espera 401). Un bloque que no se puede ejecutar lleva justo antes, en su línea:

```md
<!-- readme: no se ejecuta: la razón -->
```

El README no escribe la versión como literal (diga `VERSION` o `<VERSION>`): la guarda de `tests/test_preparar.py`
solo deja la versión en `_version.py` y en el `CHANGELOG.md`. Sus enlaces son absolutos, porque PyPI lo muestra fuera
del repositorio, y la prueba lo exige.

## El humo

`tests/humo/humo.py` llama al SDK, con el transporte por omisión (`urllib`), contra un servidor de verdad. Solo usa el
SDK y la biblioteca estándar, así que corre sobre el paquete instalado:

```sh
npx --yes @stoplight/prism-cli@5.14.2 mock contract/openapi.json -h 127.0.0.1 -p 4010 &   # la versión de los otros SDK
uv run python -I tests/humo/humo.py --prism http://127.0.0.1:4010
uv run python -I tests/humo/humo.py --sandbox
```

Contra Prism, una operación de cada grupo del cliente (ocho en total): Prism sirve los ejemplos del contrato y responde
un 4xx a un pedido que no lo cumple, así que pasar exige que el SDK arme un pedido válido y lea la respuesta 200. La
integración continua lo corre en la celda completa de `verify.yml`, sobre la rueda y el sdist instalados en entornos
limpios. Contra el sandbox (`URL_DEL_SANDBOX`), `certificaciones.v1.stats()` con credenciales de prueba: es
compartido (5 llamadas por segundo), así que corre en `.github/workflows/humo-sandbox.yml`, cada noche y a mano, nunca
en un push ni en un pull request. A diferencia del de PHP, ese job **falla** si el sandbox falla. No usa secretos: el
sandbox acepta cualquier usuario y APIKey. `tests/humo/test_humo.py` prueba el script contra un servidor local que
sirve los mismos ejemplos.

## Los vectores de conformidad

`tests/conformance/` corre los vectores de [sdk-conformance](https://github.com/enrolamiento/sdk-conformance), los
mismos que pasan los SDK de Node, .NET y PHP: `ambiente.json`, `parametros.json`, `errores.json`, `reintentos.json`,
`webhooks.json` y `utf8-corpus.json`. Los lee de la carpeta de `ENROLAMIENTO_VECTORES`:

```sh
git clone https://github.com/enrolamiento/sdk-conformance ~/sdk-conformance
git -C ~/sdk-conformance checkout vectors-v4
export ENROLAMIENTO_VECTORES=~/sdk-conformance/vectors
```

La integración continua los fija por `ref` en el paso «Conformance vectors» de `.github/workflows/verify.yml`; hoy es
el SHA de la rama `vectors-v4`, hasta que exista la etiqueta. `.github/workflows/mutation.yml` repite el mismo `ref`,
y `tests/test_flujos.py` exige que sean iguales. Para subirlo (una etiqueta nueva, `vectors-v5`):

1. Corra las pruebas en local con esa etiqueta y arregle lo que falle.
2. Cambie el `ref`, y el nombre del paso, en `verify.yml` y `mutation.yml`, en el mismo commit que los arreglos.
3. Anote en el `CHANGELOG.md` lo que cambia para el integrador, si algo cambia.

## La mutación

`mutmut` cambia el código del núcleo escrito a mano, un cambio por vez (un `<=` por `<`, un texto por otro, un
`continue` por `break`), y corre las pruebas que lo ejercitan: un mutante que no hace fallar ninguna prueba
«sobrevive» y señala un hueco. Los módulos y las pruebas están en `pyproject.toml`, `[tool.mutmut]`:
`_nucleo/clasificador.py`, `utf8.py`, `json_.py`, `reintentos.py`, `validacion.py`, `pedido.py` y `webhooks.py`.

```sh
uv run mutmut run --max-children 8   # unos 5 minutos; deja todo en mutants/ (en .gitignore)
uv run mutmut results                # los que sobrevivieron
uv run mutmut show <nombre>          # el diff de uno
uv run mutmut results --all true     # todos, con su estado
```

`.github/workflows/mutation.yml` lo corre cada lunes y a mano desde Actions, con el umbral del puntaje total como
entrada (85 por omisión): deja la tabla por módulo en el resumen del job y falla bajo el umbral. No decide un pull
request: tarda, y un mutante equivalente no es un error.

El puntaje es `(muertos + tiempo agotado) / total`. Medido el 2026-12-09, con los vectores de `vectors-v4`:

| Módulo | Mutantes | Muertos | Tiempo agotado | Sobreviven | Puntaje |
|---|---:|---:|---:|---:|---:|
| `_nucleo/clasificador.py` | 258 | 254 | 0 | 4 | 98,4 % |
| `_nucleo/json_.py` | 116 | 105 | 0 | 11 | 90,5 % |
| `_nucleo/pedido.py` | 545 | 472 | 0 | 73 | 86,6 % |
| `_nucleo/reintentos.py` | 121 | 119 | 0 | 2 | 98,3 % |
| `_nucleo/utf8.py` | 60 | 57 | 2 | 1 | 98,3 % |
| `_nucleo/validacion.py` | 232 | 198 | 1 | 33 | 85,8 % |
| `webhooks.py` | 468 | 397 | 0 | 71 | 84,8 % |
| **Total** | 1800 | 1602 | 3 | 195 | **89,2 %** |

Lo que sobrevive, por módulo, y por qué no se mata:

- **Textos de los mensajes** (la mayoría, en `validacion`, `pedido` y `webhooks`): un mensaje cambiado a `XX…XX` o a
  mayúsculas. Las pruebas comprueban lo que el mensaje dice (la opción, el tipo recibido, que no copia el valor) y no
  su redacción completa, a propósito: fijar cada frase haría que corregir una tilde rompa una prueba. Los mensajes de
  la guía que sí importan textualmente (los de los vectores) están fijados.
- **`prefijo` en `None`** en `pedido` (`validacion.entero(None, …)`): el prefijo con el id de la operación solo va en
  el mensaje; el mismo caso de arriba.
- **Equivalentes**: un valor inicial que se pisa antes de leerse (`resultado = True` en `es_html`, `leido = False` en
  `json_._cargar`), `"utf-8"` por `"UTF-8"` (el mismo códec), `-1` por `+1` o `-2` como unidad de un escape que no es
  `\uXXXX` (ninguna cae en los surrogates), `1 << 31` por `1 << 30` en el retroceso (el tope de 8 segundos llega
  antes), `es_json and …` por `es_json or …` en `leer_json` (`sin_surrogates(None)` es `None`).
- **Bucles sin fin**: un `pendientes.pop()` cambiado por `None` en `utf8` no termina; mutmut lo cuenta como «tiempo
  agotado», que es un mutante muerto.

`tests/test_bordes.py` tiene las pruebas que agregó la mutación: los bordes exactos de los rangos de surrogates, de
los 2xx, del tope de espera, de los dígitos de `Retry-After`, de la sugerencia «a una edición», del largo de un nombre
en un mensaje, de los caracteres de `url_base`, del último día de cada mes en la fecha de un webhook y de los
milisegundos que pone `webhooks.firmar`.

**Una trampa de pytest con mutmut.** mutmut corre las pruebas dentro de su propio proceso, una sesión de pytest tras
otra. pytest guarda los ids generados de `parametrize` en la marca, y en la segunda sesión los vuelve a escapar
(`é` pasa a `\xe9`, después a `\\xe9`): mutmut pide por nombre una prueba que ya no existe con ese nombre, pytest sale
con 4 y el mutante queda «sospechoso». `tests/conftest.py` borra esa memoria al comenzar cada sesión. Si actualiza
pytest y deja de hacer falta, bórrelo.

## La integración continua

`.github/workflows/ci.yml` corre en cada push a `main` y en cada pull request. Llama a
`.github/workflows/verify.yml`, el mismo flujo que corre `release.yml` antes de publicar, así que la lista de pasos
está una sola vez. La celda completa (Linux, 3.15) además arma la rueda y el sdist, los instala en entornos limpios
y corre el humo contra Prism sobre cada uno. Las acciones van fijadas por SHA, con un comentario con su versión
exacta (`tests/test_flujos.py` y `tests/test_release_flujos.py` lo exigen). Aparte, cada noche,
`humo-sandbox.yml`, y cada semana, `mutation.yml`.

## Las doce decisiones

Este SDK cumple las doce decisiones de la
[guía de diseño](https://github.com/enrolamiento/sdk-conformance/blob/main/GUIDELINES.md) de los SDK de
Enrolamiento. Dónde se cumple cada una (las rutas de `_nucleo/` son de `src/enrolamiento/_nucleo/`):

| # | Decisión | Dónde se cumple |
|---|---|---|
| 1 | **Nombres** | `src/enrolamiento/_generated/grupos.py` (un grupo por `x-sdk-group`, un método por `x-sdk-name` en snake_case) y `_generated/enums.py`, escritos por `tools/generate.py`; los parámetros como argumentos con nombre, con los nombres del contrato, y los de cabecera sin `X-` en snake_case (`consultar_sii`), declarados en `_generated/opciones.py`. Pruebas en `tests/test_generador.py`, `tests/test_cliente.py` y la foto de `tests/test_api_publica.py`. Las opciones de la llamada son `timeout_ms`, `max_reintentos` y `cabeceras`: **Python sincrónico no tiene una cancelación estándar** (el `signal` de Node, el `CancellationToken` de .NET), así que, como en PHP, no hay opción de cancelación; el tope total por intento de `timeout_ms` cubre el caso práctico. |
| 2 | **`ambiente`** | `_nucleo/validacion.py` (`ambiente`: solo el `int` 0 o 1; `"0"`, `0.0`, `False` y `True` son `ErrorDeConfiguracion`) y `_nucleo/pedido.py` (`_ambiente`: de la llamada o del cliente, y dónde va según el catálogo); vectores de `ambiente.json` en `tests/conformance/test_vectores_parametros.py`. |
| 3 | **Claves desconocidas** | `_nucleo/pedido.py` (`rechazar_desconocidas`) y `_nucleo/validacion.py` (`parecida`, `a_una_edicion`, la sugerencia); vectores de `parametros.json` en `tests/conformance/test_vectores_parametros.py`, pruebas en `tests/test_cliente.py` y `tests/test_bordes.py`. |
| 4 | **Reintentos solo según el contrato** | `_nucleo/reintentos.py` (las reglas 1 a 6 en orden, el tope, el retroceso y `Retry-After`, como función pura con el azar inyectado) y `_nucleo/ejecutor.py` (el ciclo de intentos y la espera); pruebas en `tests/test_reintentos.py` y vectores en `tests/conformance/test_vectores_reintentos.py`. |
| 5 | **Errores** | `src/enrolamiento/_errores.py` (la jerarquía, con constructores solo por nombre) y `_nucleo/clasificador.py` (la clasificación de una respuesta, en el orden de la guía); el transporte por omisión, `_nucleo/transporte_urllib.py` (sin redirecciones, TLS siempre verificado, proxies del entorno, tope total por intento). Pruebas en `tests/test_errores.py`, `tests/test_clasificador.py` y `tests/test_transporte_urllib.py`, y vectores en `tests/conformance/test_vectores_errores.py`. |
| 6 | **Mensajes** | `_nucleo/validacion.py` (`describir`, `nombre_para_mensaje`) y los mensajes de `_nucleo/`: en español, con «usted», sin el valor de un parámetro de texto, la APIKey ni la `url_base`. `_nucleo/secreto.py` guarda la APIKey y los secretos fuera del objeto (`repr`, `vars`, `pickle` y `copy` no los ven). Pruebas en `tests/test_sin_secretos.py` y `tests/test_secreto.py`. |
| 7 | **Webhooks** | `src/enrolamiento/webhooks.py` (`verificar`, `firmar`, `CabecerasDeWebhook`); pruebas en `tests/test_webhooks.py` y vectores en `tests/conformance/test_vectores_webhooks.py`. |
| 8 | **Credenciales del entorno** | `_nucleo/entorno.py` (`ENROLAMIENTO_USUARIO`, `ENROLAMIENTO_APIKEY`, `ENROLAMIENTO_WEBHOOK_SECRETO`) y `_nucleo/ejecutor.py` (se leen en el primer pedido, una vez, bajo un candado; nunca al importar). Pruebas en `tests/test_entorno.py` y `tests/test_cliente.py`, que también lanza el primer pedido desde muchos hilos a la vez y exige un solo transporte (la celda sin GIL la corre). |
| 9 | **Sandbox** | `URL_DEL_SANDBOX`, exportada por `enrolamiento`; contra el sandbox de verdad, `tests/humo/humo.py --sandbox` en `.github/workflows/humo-sandbox.yml`, cada noche. El README lo enseña en «Probar sin cuenta» y «Probar su integración». |
| 10 | **Publicación** | `.github/workflows/release.yml` y [RELEASING.md](https://github.com/enrolamiento/enrolamiento-python/blob/main/RELEASING.md): PyPI por publicación de confianza, con atestaciones; la etiqueta `vX.Y.Z` la crea solo ese flujo, tras la aprobación del environment `release`. `tools/preparar.py` sube la versión y fecha el CHANGELOG; `tools/release/` arma las notas y compara con PyPI. Pruebas en `tests/test_preparar.py`, `tests/test_release_*.py` y `tests/test_empaquetado.py`. |
| 11 | **Versión del contrato** | `src/enrolamiento/_version.py` (`VERSION`, la única fuente; `hatchling` la lee), `_generated/operaciones.py` (`VERSION_DEL_CONTRATO`, generado), `_nucleo/pedido.py` (`User-Agent: enrolamiento-python/<VERSION>`, con el del integrador detrás) y `tools/generate.py --check`. La integración continua falla si regenerar da diff. Pruebas en `tests/test_generador.py`, `tests/test_cliente.py` y la guarda de `tests/test_preparar.py`. |
| 12 | **Conformidad** | `tests/conformance/` (`vectores.py` carga los archivos de `ENROLAMIENTO_VECTORES`; `llamada.py` arma la llamada de cada vector), fijados en la integración continua a `vectors-v4` (arriba, «Los vectores de conformidad»). |

## Publicar una versión

Está en [RELEASING.md](https://github.com/enrolamiento/enrolamiento-python/blob/main/RELEASING.md): un solo flujo,
`Release`, con la aprobación del environment `release`.
