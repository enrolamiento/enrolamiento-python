from enrolamiento import ErrorDeApi, ErrorDeLimite, ErrorDeNegocio


def test_url_de_ayuda_codifica_el_codigo() -> None:
    e = ErrorDeNegocio(
        operacion="op",
        status=400,
        codigo="A B",
        subcodigo=None,
        mensaje="m",
        reintentable=None,
        cabeceras={"X-Codigo-Error": "A B"},
        cuerpo="",
    )
    assert e.url_de_ayuda.endswith("#error-A%20B")
    assert e.cabeceras == {"x-codigo-error": "A B"}
    assert isinstance(e, ErrorDeApi)


def test_mensaje_vacio_usa_el_por_omision() -> None:
    e = ErrorDeLimite(
        operacion="op",
        status=409,
        codigo=None,
        subcodigo=None,
        mensaje=" \n",
        reintentable=None,
        cabeceras={},
        cuerpo="",
    )
    assert e.mensaje == "La API respondió con un error sin mensaje."
    assert e.reintentar_en_ms == 60000
