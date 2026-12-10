# enrolamiento

SDK oficial de la API de [Enrolamiento](https://developers.enrolamiento.cl) para Python 3.11 o más nuevo, sin
dependencias.

> En construcción: todavía no hay una versión publicada en PyPI. Este README se completa antes de la primera.

## Desarrollo

Con [uv](https://docs.astral.sh/uv/):

```sh
uv sync
uv run ruff check
uv run mypy
uv run pyright
uv run coverage run -m pytest && uv run coverage report
```

Las pruebas de conformidad leen los vectores de la carpeta que diga `ENROLAMIENTO_VECTORES` (los de
[enrolamiento/sdk-conformance](https://github.com/enrolamiento/sdk-conformance)).

## Seguridad

Una vulnerabilidad se reporta en privado, como dice [SECURITY.md](SECURITY.md).

## Licencia

MIT. Ver [LICENSE](LICENSE).
