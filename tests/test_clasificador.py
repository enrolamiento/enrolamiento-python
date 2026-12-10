"""El clasificador de errores (`_nucleo/clasificador.py`), regla a regla como `ClasificadorDeErrores.php`."""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Mapping

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from enrolamiento import (
    ErrorDeApi,
    ErrorDeAutenticacion,
    ErrorDeFramework,
    ErrorDeLimite,
    ErrorDeNegocio,
    ErrorDeTiempoAgotado,
)
from enrolamiento._nucleo.clasificador import (
    BLANCO,
    MENSAJE_2XX_NO_JSON,
    MENSAJE_HTML_CON_MENSAJE,
    MENSAJE_HTML_DE_INTERMEDIARIO,
    clasificar,
    error_2xx_no_json,
    es_html,
    minusculas_ascii,
    recortar,
)
from enrolamiento._nucleo.utf8 import tiene_surrogates

OPERACION = "certificaciones_v1_consultar"
GUIA = "https://developers.enrolamiento.cl/docs/errores-y-reintentos/"
SIN_MENSAJE = "La API respondió con un error sin mensaje."
LIMITE = "Se excedió el número de pedidos permitido."
CREDENCIALES = "La API rechazó las credenciales."
F = "\ufffd"


def _clasificar(status: int, cabeceras: Mapping[str, str], cuerpo: bytes | str) -> ErrorDeApi:
    bytes_ = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    return clasificar(operacion=OPERACION, status=status, cabeceras=cabeceras, cuerpo=bytes_)


def test_los_textos_fijos_son_los_de_la_guia() -> None:
    assert MENSAJE_HTML_CON_MENSAJE == (
        "El mensaje del error viene en HTML y no se muestra aquí; la respuesta completa está en el error."
    )
    assert MENSAJE_HTML_DE_INTERMEDIARIO == (
        "La API respondió con una página HTML y no con un error de la API; puede venir de un intermediario, como un "
        "firewall o un proxy."
    )
    assert MENSAJE_2XX_NO_JSON == (
        "La API respondió con éxito (status 2xx), pero con un cuerpo que no es JSON. La operación pudo realizarse: "
        "verifique su resultado antes de repetirla, porque repetirla podría hacerla dos veces (por ejemplo, timbrar "
        "folios otra vez). El SDK no la reintenta. La respuesta completa está en el error."
    )


# El orden de la guía 5


def test_409_sin_codigo_es_error_de_limite() -> None:
    error = _clasificar(409, {}, "")
    assert type(error) is ErrorDeLimite
    assert error.reintentar_en_ms == 60000
    assert error.codigo is None
    assert error.mensaje == LIMITE
    assert error.url_de_ayuda == GUIA
    assert error.operacion == OPERACION


def test_409_con_codigo_es_negocio() -> None:
    error = _clasificar(409, {"X-Codigo-Error": "CERT_EN_PROCESO"}, "CERT_EN_PROCESO:Hay un proceso en curso.")
    assert type(error) is ErrorDeNegocio
    assert error.codigo == "CERT_EN_PROCESO"
    assert error.mensaje == "Hay un proceso en curso."


def test_401() -> None:
    sin_cuerpo = _clasificar(401, {}, "")
    con_message = _clasificar(401, {}, '{"Message":"Authorization has been denied for this request."}')
    con_html = _clasificar(401, {}, "<html><body>401 Unauthorized</body></html>")
    message_html = _clasificar(401, {}, '{"Message":"<html><body>Unauthorized</body></html>"}')
    assert type(sin_cuerpo) is ErrorDeAutenticacion
    assert sin_cuerpo.mensaje == CREDENCIALES
    assert con_message.mensaje == "Authorization has been denied for this request."
    assert con_html.mensaje == CREDENCIALES
    assert message_html.mensaje == CREDENCIALES


def test_401_con_codigo_sigue_siendo_autenticacion() -> None:
    error = _clasificar(401, {"X-Codigo-Error": "SEC_USER_NOT_AUTHENTICATED"}, "SEC_USER_NOT_AUTHENTICATED:x")
    assert type(error) is ErrorDeAutenticacion
    assert error.codigo is None


def test_504_sin_codigo_es_tiempo_agotado_y_con_codigo_es_negocio() -> None:
    sin_codigo = _clasificar(504, {}, "<html>Gateway Timeout</html>")
    con_codigo = _clasificar(504, {"X-Codigo-Error": "SII_ERROR_CXN"}, "SII_ERROR_CXN:El SII no respondió.")
    assert type(sin_codigo) is ErrorDeTiempoAgotado
    assert sin_codigo.mensaje == (
        "La capa de entrada cortó el pedido a los 60 segundos; el pedido puede seguir en curso."
    )
    assert type(con_codigo) is ErrorDeNegocio
    assert con_codigo.codigo == "SII_ERROR_CXN"


def test_codigo_en_cabecera_con_subcodigo_en_el_cuerpo() -> None:
    error = _clasificar(500, {"X-Codigo-Error": "CAF_UNKNOWN"}, "CAF_UNKNOWN:SUB:texto")
    assert (error.codigo, error.subcodigo, error.mensaje) == ("CAF_UNKNOWN", "SUB", "texto")
    assert error.url_de_ayuda == GUIA + "#error-CAF_UNKNOWN"
    assert str(error) == OPERACION + " (HTTP 500) CAF_UNKNOWN:SUB: texto"


def test_codigo_en_cabecera_y_cuerpo_sin_el_codigo() -> None:
    error = _clasificar(500, {"X-Codigo-Error": "UKN"}, "Error desconocido del SII.")
    assert (error.codigo, error.subcodigo, error.mensaje) == ("UKN", None, "Error desconocido del SII.")


def test_reintentable_se_normaliza() -> None:
    si = _clasificar(500, {"X-Codigo-Error": "SII_ERROR_CXN", "X-Reintentable": " SI "}, "SII_ERROR_CXN:x")
    talvez = _clasificar(500, {"X-Codigo-Error": "UKN", "X-Reintentable": "talvez"}, "UKN:x")
    desconocido = _clasificar(500, {"x-codigo-error": "UKN", "x-reintentable": "Desconocido"}, "UKN:x")
    con_acento = _clasificar(500, {"X-Codigo-Error": "UKN", "X-Reintentable": "SÍ"}, "UKN:x")
    sin_codigo = _clasificar(500, {"X-Reintentable": "si"}, "x")
    assert si.reintentable == "si"
    assert talvez.reintentable is None
    assert desconocido.reintentable == "desconocido"
    assert con_acento.reintentable is None
    assert sin_codigo.reintentable is None


def test_json_con_message_es_framework() -> None:
    error = _clasificar(404, {}, '{"Message":"x"}')
    assert type(error) is ErrorDeFramework
    assert error.codigo is None
    assert error.mensaje == "x"


@pytest.mark.parametrize("cuerpo", ['{"error":"x"}', '{"Message":1}', '{"Message":', '["Message"]', '{"Message":NaN}'])
def test_json_sin_message_de_texto_es_negocio_sin_codigo(cuerpo: str) -> None:
    error = _clasificar(400, {}, cuerpo)
    assert type(error) is ErrorDeNegocio
    assert error.codigo is None


def test_codigo_solo_en_el_cuerpo() -> None:
    sin_sub = _clasificar(500, {}, "RUT_INVALIDO:El RUT no es válido.")
    con_sub = _clasificar(500, {}, "CERT_ERROR:CERT_REVOCADO:El certificado\nfue revocado.")
    assert (sin_sub.codigo, sin_sub.subcodigo, sin_sub.mensaje) == ("RUT_INVALIDO", None, "El RUT no es válido.")
    assert (con_sub.codigo, con_sub.subcodigo, con_sub.mensaje) == (
        "CERT_ERROR",
        "CERT_REVOCADO",
        "El certificado\nfue revocado.",
    )


@pytest.mark.parametrize("cuerpo", ["rut_invalido:x", " UKN:x", "ÑU:x", "1UKN:x", "UKN :x"])
def test_lo_que_no_es_un_codigo_en_mayusculas_ascii_no_es_codigo(cuerpo: str) -> None:
    error = _clasificar(500, {}, cuerpo)
    assert error.codigo is None
    assert error.mensaje == cuerpo


def test_el_resto_es_negocio_sin_codigo_con_mensaje_nunca_vacio() -> None:
    assert _clasificar(500, {}, "Ocurrió un error.").mensaje == "Ocurrió un error."
    assert _clasificar(500, {}, "").mensaje == SIN_MENSAJE
    assert _clasificar(500, {}, "  \n").mensaje == SIN_MENSAJE
    assert _clasificar(500, {"X-Codigo-Error": "UKN"}, "UKN:").mensaje == SIN_MENSAJE


# HTML


def test_html_sin_codigo_da_el_texto_de_intermediario_y_el_cuerpo_completo() -> None:
    cuerpo = "<html>\n<head><title>403 Forbidden</title></head>\n<body>Request blocked.</body>\n</html>"
    error = _clasificar(403, {"Content-Type": "text/html"}, cuerpo)
    assert type(error) is ErrorDeNegocio
    assert error.mensaje == MENSAJE_HTML_DE_INTERMEDIARIO
    assert "<html" not in str(error).lower()
    assert error.cuerpo == cuerpo


@pytest.mark.parametrize(
    ("status", "cabeceras", "cuerpo"),
    [
        (500, {"X-Codigo-Error": "UKN"}, "UKN:<html><body>x</body></html>"),
        (500, {}, "UKN:<!DOCTYPE html><p>x</p>"),
        (500, {}, "CERT_ERROR:CERT_REVOCADO:<body>x</body>"),
        (500, {"X-Codigo-Error": "UKN"}, "<html>x</html>"),
        (404, {}, '{"Message":"<html><body>Not Found</body></html>"}'),
    ],
)
def test_html_con_codigo_o_en_el_message_da_html_con_mensaje(
    status: int, cabeceras: dict[str, str], cuerpo: str
) -> None:
    assert _clasificar(status, cabeceras, cuerpo).mensaje == MENSAJE_HTML_CON_MENSAJE


def test_html_en_el_409_y_el_504_da_su_texto_de_siempre() -> None:
    assert _clasificar(409, {}, "<html><body>Too many</body></html>").mensaje == LIMITE
    assert _clasificar(504, {}, "<html><body>Timeout</body></html>").mensaje.startswith("La capa de entrada")


@pytest.mark.parametrize(
    ("texto", "html"),
    [
        ("<html>", True),
        ("<HTML>", True),
        ("<!DOCTYPE html>", True),
        ("<!doctype", True),
        ("<?xml version='1.0'?>", True),
        ("<?XML", True),
        ("<head><title>x</title></head>", True),
        ("<body/>", True),
        ('<html lang="es">', True),
        ("Respuesta cortada <html", True),
        ("<body", True),
        ("Error 403\n<body>x</body>", True),
        ("\ufeff<body>x</body>", True),
        ("\u00a0<head>", True),
        ("\x00\v\f<head>", True),
        ("<html\v>", True),
        ("<header> falta", False),
        ("Respuesta del <bodyguard>", False),
        ("x <head>", False),  # head solo cuenta al comienzo
        ("x <!doctype html>", False),
        ("x <?xml", False),
        ("\u2003<head><title>x</title></head>", False),  # U+2003 no es blanco
        ("\u2003<html>", True),  # pero <html> cuenta en cualquier parte
        ("\ufffd<head>", False),
        ("<html\u00a0>", False),  # un espacio que no es ASCII no cierra la etiqueta
        ("<htİml>", False),
        ("<İtml>", False),
        ("<ıtml>", False),
        ("<rut> es obligatorio", False),
        ("", False),
        ("<", False),
    ],
)
def test_es_html(texto: str, html: bool) -> None:
    assert es_html(texto) is html


def test_es_html_falla_cerrado(monkeypatch: pytest.MonkeyPatch) -> None:
    import enrolamiento._nucleo.clasificador as modulo

    class _Roto:
        def search(self, _texto: str) -> None:
            raise RuntimeError("límite")

    monkeypatch.setattr(modulo, "_MARCADO", _Roto())
    assert es_html("texto común") is True
    error = _clasificar(500, {}, "texto común")
    assert error.mensaje == MENSAJE_HTML_DE_INTERMEDIARIO
    assert error.__context__ is None


# Blanco y cabeceras


def test_el_recorte_incluye_el_espacio_duro_y_el_salto_de_pagina() -> None:
    assert _clasificar(500, {}, "\u00a0\f\v ").mensaje == SIN_MENSAJE
    codigo = _clasificar(500, {"X-Codigo-Error": "\u00a0UKN\f", "X-Reintentable": "\u00a0No\f"}, "UKN:x")
    assert (codigo.codigo, codigo.reintentable, codigo.mensaje) == ("UKN", "no", "x")
    assert _clasificar(409, {}, "\u00a0Demasiados pedidos.\f").mensaje == "Demasiados pedidos."
    assert _clasificar(500, {}, "Está mal à").mensaje == "Está mal à"


def test_u2003_no_es_blanco() -> None:
    assert _clasificar(500, {}, "\u2003").mensaje == "\u2003"
    assert recortar("\u2003x\u2003") == "\u2003x\u2003"
    assert recortar(BLANCO + "x" + BLANCO) == "x"


def test_un_cuerpo_que_solo_es_un_bom() -> None:
    assert _clasificar(500, {}, b"\xef\xbb\xbf").mensaje == SIN_MENSAJE
    con_texto = _clasificar(500, {}, b"\xef\xbb\xbf Ocurri\xc3\xb3 un error.\xef\xbb\xbf")
    assert con_texto.mensaje == "\ufeff Ocurrió un error.\ufeff"
    assert _clasificar(409, {}, b"\xef\xbb\xbf").mensaje == LIMITE


def test_cabeceras_repetidas_con_otras_mayusculas_gana_la_ultima() -> None:
    cabeceras = {
        "X-Codigo-Error": "PRIMERO",
        "x-codigo-error": "ULTIMO",
        "X-Reintentable": "no",
        "x-reintentable": "si",
    }
    error = _clasificar(500, cabeceras, "ULTIMO:x")
    assert (error.codigo, error.reintentable, error.mensaje) == ("ULTIMO", "si", "x")
    assert error.cabeceras == {"x-codigo-error": "ULTIMO", "x-reintentable": "si"}


def test_la_url_de_ayuda_codifica_el_codigo() -> None:
    error = _clasificar(500, {"X-Codigo-Error": "COD#1"}, "COD#1:x")
    assert (error.codigo, error.mensaje) == ("COD#1", "x")
    assert error.url_de_ayuda == GUIA + "#error-COD%231"


def test_un_codigo_en_cabecera_con_surrogates_se_repara() -> None:
    error = _clasificar(500, {"X-Codigo-Error": "UKN\udcff"}, "x")
    assert error.codigo == "UKN" + F
    assert error.url_de_ayuda.endswith("#error-UKN%EF%BF%BD")


def test_minusculas_ascii() -> None:
    assert minusculas_ascii("X-Codigo-ÉRROR K İ") == "x-codigo-Érror K İ"


# U4: el texto de U1


@pytest.mark.parametrize(
    ("status", "cabeceras", "cuerpo", "clase", "codigo", "subcodigo", "mensaje"),
    [
        (400, {}, b"X\xe2\x82Y", ErrorDeNegocio, None, None, f"X{F}Y"),
        (500, {}, b"X\x80Y", ErrorDeNegocio, None, None, f"X{F}Y"),
        (400, {}, b"CERT_EN_PROCESO:X\xe2\x82Y", ErrorDeNegocio, "CERT_EN_PROCESO", None, f"X{F}Y"),
        (500, {}, b"CERT_ERROR:CERT_REVOCADO:X\xc0\xafY", ErrorDeNegocio, "CERT_ERROR", "CERT_REVOCADO", f"X{F}{F}Y"),
        (500, {"X-Codigo-Error": "UKN"}, b"UKN:X\xf4\x90\x80\x80Y", ErrorDeNegocio, "UKN", None, f"X{F * 4}Y"),
        (500, {"X-Codigo-Error": "UKN"}, b"X\xed\xa0\x80Y", ErrorDeNegocio, "UKN", None, f"X{F * 3}Y"),
        (500, {}, b'{"Message":"X\xe2\x82Y"}', ErrorDeFramework, None, None, f"X{F}Y"),
        (404, {}, b'{"a\xff":1,"Message":"X\x80Y"}', ErrorDeFramework, None, None, f"X{F}Y"),
        (409, {}, b" X\xe2\x82Y ", ErrorDeLimite, None, None, f"X{F}Y"),
        (401, {}, b"X\x80Y", ErrorDeAutenticacion, None, None, f"X{F}Y"),
        (401, {}, b'{"Message":"X\x80Y"}', ErrorDeAutenticacion, None, None, f"X{F}Y"),
        (
            400,
            {"Content-Type": "text/plain; charset=iso-8859-1"},
            b"Pe\xf1alol\xe9n",
            ErrorDeNegocio,
            None,
            None,
            f"Pe{F}alol{F}n",
        ),
        (403, {}, b"\xa0<head>", ErrorDeNegocio, None, None, F + "<head>"),
        (403, {}, b"\xc2\xa0<head>", ErrorDeNegocio, None, None, MENSAJE_HTML_DE_INTERMEDIARIO),
        (403, {}, b"\xa0<html>", ErrorDeNegocio, None, None, MENSAJE_HTML_DE_INTERMEDIARIO),
        (403, {}, b"\xef\xbb<head>", ErrorDeNegocio, None, None, F + "<head>"),
        (500, {}, b"\x80\x80", ErrorDeNegocio, None, None, F + F),
        (500, {}, rb'{"Message":"x\ud800"}', ErrorDeFramework, None, None, f"x{F}"),
        (500, {}, rb'{"Message":"\ud83d\ude00"}', ErrorDeFramework, None, None, "😀"),
        (500, {}, rb'{"Message":"\\ud800"}', ErrorDeFramework, None, None, r"\ud800"),
        (500, {}, rb'{"Message":"\udc00"}', ErrorDeFramework, None, None, F),
        (500, {}, rb'{"Mess\ud800age":"x","Message":"y"}', ErrorDeFramework, None, None, "y"),
        (401, {}, rb'{"Message":"Sin acceso \ud800"}', ErrorDeAutenticacion, None, None, f"Sin acceso {F}"),
        (400, {}, rb'{"\u0000a":1,"Message":"x"}', ErrorDeFramework, None, None, "x"),
    ],
)
def test_la_clasificacion_lee_el_texto_de_u1(
    *,
    status: int,
    cabeceras: dict[str, str],
    cuerpo: bytes,
    clase: type[ErrorDeApi],
    codigo: str | None,
    subcodigo: str | None,
    mensaje: str,
) -> None:
    error = _clasificar(status, cabeceras, cuerpo)
    assert type(error) is clase
    assert (error.codigo, error.subcodigo, error.mensaje) == (codigo, subcodigo, mensaje)
    assert error.cuerpo == cuerpo.decode("utf-8", "replace")
    str(error).encode("utf-8")


# El 2xx que no es JSON


def test_el_error_del_2xx_no_json() -> None:
    error = error_2xx_no_json(
        operacion=OPERACION, status=200, cabeceras={"X-Codigo-Error": "UKN", "X-Reintentable": "si"}, texto="<html>"
    )
    assert type(error) is ErrorDeApi
    assert (error.status, error.codigo, error.subcodigo, error.reintentable) == (200, None, None, None)
    assert error.mensaje == MENSAJE_2XX_NO_JSON
    assert error.cuerpo == "<html>"
    assert error.url_de_ayuda == GUIA


# Propiedades


_PREFIJOS = [b"", b"UKN:", b"CERT_ERROR:CERT_REVOCADO:", b'{"Message":"', b"<html>", b"\xef\xbb\xbf", b" ", b"\xc2\xa0"]
_ESTADOS = [400, 401, 403, 404, 409, 429, 500, 502, 503, 504]
_ETIQUETA = re.compile(r"<(?:html|body|head|!doctype|\?xml)", re.IGNORECASE | re.ASCII)


@settings(max_examples=2000)
@given(
    st.sampled_from(_ESTADOS),
    st.sampled_from(_PREFIJOS),
    st.binary(max_size=16),
    st.none() | st.text(max_size=6) | st.binary(max_size=4).map(lambda b: b.decode("latin-1")),
    st.none() | st.text(max_size=12),
)
def test_el_clasificador_es_total(
    status: int, prefijo: bytes, resto: bytes, codigo: str | None, reintentable: str | None
) -> None:
    cabeceras: dict[str, str] = {}
    if codigo is not None:
        cabeceras["X-Codigo-Error"] = codigo
    if reintentable is not None:
        cabeceras["X-Reintentable"] = reintentable
    cuerpo = prefijo + resto
    error = clasificar(operacion=OPERACION, status=status, cabeceras=cabeceras, cuerpo=cuerpo)

    assert isinstance(error, ErrorDeApi)
    assert recortar(error.mensaje) != ""
    assert not es_html(error.mensaje)
    assert not tiene_surrogates([error.mensaje, error.codigo, error.subcodigo, error.cuerpo, str(error)])
    assert error.cuerpo == cuerpo.decode("utf-8", "replace")
    assert error.reintentable in (None, "si", "no", "desconocido")
    assert error.__cause__ is None
    assert error.__context__ is None


@settings(max_examples=500)
@given(st.sampled_from(_ESTADOS), st.text(max_size=40))
def test_el_mensaje_nunca_trae_una_etiqueta_html_al_comienzo(status: int, texto: str) -> None:
    error = _clasificar(status, {}, "<html>" + texto)
    assert _ETIQUETA.match(error.mensaje) is None


# Rendimiento lineal


def _segundos(funcion: Callable[[], object]) -> float:
    mejor = float("inf")
    for _ in range(5):
        inicio = time.perf_counter()
        funcion()
        mejor = min(mejor, time.perf_counter() - inicio)
    return mejor


_HOSTILES: dict[str, Callable[[int], bytes]] = {
    "blanco y un texto": lambda n: b" " * n + b"x",
    "espacios duros": lambda n: b"\xc2\xa0" * n + b"<h",
    "signos menor": lambda n: b"<" * n,
    "casi etiquetas": lambda n: b"<htm" * (n // 4),
    "casi etiquetas al comienzo": lambda n: b"\n" * (n // 2) + b"<hea" * (n // 8),
    "texto con blanco interior": lambda n: b"x" + b" " * n + b"y",
    "codigo y blanco": lambda n: b"UKN:" + b" " * n,
    "codigo largo": lambda n: b"A" * n,
    "codigo largo con dos puntos al final": lambda n: b"A" * n + b":",
    "json con surrogates": lambda n: b'{"Message":"' + b"\\ud800" * (n // 6) + b'"}',
    "bytes invalidos": lambda n: b"\x80" * n,
}


@pytest.mark.parametrize("nombre", list(_HOSTILES))
def test_el_clasificador_es_lineal(nombre: str) -> None:
    generar = _HOSTILES[nombre]
    grande = generar(1_600_000)
    cuarto = generar(400_000)

    t_grande = _segundos(lambda: clasificar(operacion=OPERACION, status=500, cabeceras={}, cuerpo=grande))
    t_cuarto = _segundos(lambda: clasificar(operacion=OPERACION, status=500, cabeceras={}, cuerpo=cuarto))

    # Lineal: cuatro veces el tamaño, unas cuatro veces el tiempo. Cuadrático serían dieciséis. Margen generoso
    # para una máquina cargada, y un piso de 10 ms para que el ruido no decida.
    assert t_grande <= max(t_cuarto * 10, 0.01), f"{nombre}: {t_cuarto:.4f}s → {t_grande:.4f}s"
