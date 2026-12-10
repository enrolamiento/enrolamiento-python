"""`vectors/utf8-corpus.json` (regla U1 de la guía 5): 5000 cuerpos y los code points que da U1 para cada uno.

Se comprueba el decodificador y el camino real del cliente: cada cuerpo como un 500 da un error cuyo `cuerpo` es el
texto de U1, y como un 200 nunca deja un surrogate en lo devuelto (un JSON con bytes inválidos en sus textos es éxito).
"""

from __future__ import annotations

from collections.abc import Sequence

from vectores import CasoDelCorpus, corpus

from enrolamiento import ClienteEnrolamiento, ErrorDeApi
from enrolamiento._nucleo.utf8 import decodificar, tiene_surrogates
from enrolamiento.transporte import Respuesta

_CORPUS = corpus()


class _Fijo:
    """Responde siempre lo que se le pone en `respuesta`."""

    def __init__(self) -> None:
        self.respuesta = Respuesta(status=200, cabeceras={}, cuerpo=b"")

    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        return self.respuesta


def _puntos(texto: str) -> list[int]:
    return [ord(c) for c in texto]


def _fallas(prueba: str, casos: list[CasoDelCorpus], obtenido: list[list[int]]) -> list[str]:
    return [
        f"{prueba} #{c.id} ({c.tipo}): {c.bytes.hex()}" for c, o in zip(casos, obtenido, strict=True) if o != c.esperado
    ]


def _cliente() -> tuple[ClienteEnrolamiento, _Fijo]:
    transporte = _Fijo()
    cliente = ClienteEnrolamiento(usuario="u", apikey="k", transporte=transporte, max_reintentos=0)
    return cliente, transporte


def test_el_corpus_tiene_5000_casos_y_el_primero_es_la_tabla_3_8() -> None:
    assert len(_CORPUS) == 5000
    assert _CORPUS[0].bytes == bytes.fromhex("61F18080E180C2628063 80BF64".replace(" ", ""))


def test_el_decodificador_da_el_esperado_en_todo_el_corpus() -> None:
    assert _fallas("decodificar", _CORPUS, [_puntos(decodificar(c.bytes)) for c in _CORPUS]) == []


def test_el_cuerpo_de_un_error_del_cliente_es_el_texto_de_u1() -> None:
    cliente, transporte = _cliente()
    obtenido: list[list[int]] = []
    for caso in _CORPUS:
        transporte.respuesta = Respuesta(status=500, cabeceras={}, cuerpo=caso.bytes)
        error: ErrorDeApi | None = None
        try:
            cliente.certificaciones.v1.stats()
        except ErrorDeApi as e:
            error = e
        assert error is not None
        assert not tiene_surrogates(error.mensaje)
        obtenido.append(_puntos(error.cuerpo))
    assert _fallas("cliente, 500", _CORPUS, obtenido) == []


def test_un_2xx_del_cliente_nunca_deja_surrogates() -> None:
    cliente, transporte = _cliente()
    for caso in _CORPUS:
        transporte.respuesta = Respuesta(status=200, cabeceras={}, cuerpo=caso.bytes)
        datos: object = None
        error: ErrorDeApi | None = None
        try:
            datos = cliente.certificaciones.v1.stats()
        except ErrorDeApi as e:
            error = e
        if error is not None:
            # «2xx no JSON»: el cuerpo es el texto de U1, completo.
            assert _puntos(error.cuerpo) == caso.esperado
            assert caso.tipo != "json", caso.bytes.hex()
        else:
            assert not tiene_surrogates(datos)
