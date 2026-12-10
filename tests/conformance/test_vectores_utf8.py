"""`vectors/utf8-corpus.json` (regla U1 de la guía 5): 5000 cuerpos y los code points que da U1 para cada uno.

Se comprueba el decodificador y el camino real de una respuesta: el `cuerpo` del error que da el clasificador es el
texto de U1, y un 2xx con el mismo cuerpo nunca deja un surrogate.
"""

from __future__ import annotations

from vectores import CasoDelCorpus, corpus

from enrolamiento._nucleo.clasificador import clasificar
from enrolamiento._nucleo.json_ import leer_cuerpo_2xx
from enrolamiento._nucleo.utf8 import decodificar, tiene_surrogates

_CORPUS = corpus()


def _puntos(texto: str) -> list[int]:
    return [ord(c) for c in texto]


def _fallas(prueba: str, casos: list[CasoDelCorpus], obtenido: list[list[int]]) -> list[str]:
    return [
        f"{prueba} #{c.id} ({c.tipo}): {c.bytes.hex()}" for c, o in zip(casos, obtenido, strict=True) if o != c.esperado
    ]


def test_el_corpus_tiene_5000_casos_y_el_primero_es_la_tabla_3_8() -> None:
    assert len(_CORPUS) == 5000
    assert _CORPUS[0].bytes == bytes.fromhex("61F18080E180C2628063 80BF64".replace(" ", ""))


def test_el_decodificador_da_el_esperado_en_todo_el_corpus() -> None:
    assert _fallas("decodificar", _CORPUS, [_puntos(decodificar(c.bytes)) for c in _CORPUS]) == []


def test_el_cuerpo_de_un_error_es_el_texto_de_u1() -> None:
    obtenido = [_puntos(clasificar(operacion="op", status=500, cabeceras={}, cuerpo=c.bytes).cuerpo) for c in _CORPUS]
    assert _fallas("clasificar", _CORPUS, obtenido) == []


def test_un_2xx_con_el_cuerpo_del_corpus_nunca_deja_surrogates() -> None:
    for caso in _CORPUS:
        lectura = leer_cuerpo_2xx(caso.bytes)
        assert _puntos(lectura.texto) == caso.esperado
        assert not tiene_surrogates(lectura.datos)
        if caso.tipo == "json":
            # Un JSON válido con bytes inválidos dentro de sus textos: éxito, con un U+FFFD por subparte (U2).
            assert lectura.tipo == "valor", caso.bytes.hex()
