"""La política de reintentos (`_nucleo/reintentos.py`), regla a regla como `Reintentos.php` (guía 4)."""

from __future__ import annotations

import math
from collections.abc import Mapping

import pytest
from hypothesis import given
from hypothesis import strategies as st

from enrolamiento import ErrorDeApi, ErrorDeConexion
from enrolamiento._nucleo.clasificador import clasificar, error_2xx_no_json
from enrolamiento._nucleo.operacion import Operacion, Reintentable
from enrolamiento._nucleo.reintentos import espera_antes_de_reintentar, retry_after_ms
from enrolamiento.transporte import FallaDeRed


def _operacion(
    *,
    ident: str = "op",
    idempotente: bool,
    automatico: tuple[str, ...] = ("409",),
    manual: tuple[str, ...] = (),
    nunca: tuple[str, ...] = (),
    irreversible: bool = False,
) -> Operacion:
    return Operacion(
        id=ident,
        grupo=("g",),
        nombre="n",
        metodo="GET",
        ruta="/x",
        en_ruta=(),
        en_query=(),
        en_cabecera={},
        en_cuerpo=(),
        cuerpo="ninguno",
        idempotente=idempotente,
        irreversible=irreversible,
        ambiente="no",
        ambiente_obligatorio=False,
        query_fija={},
        reintentable=Reintentable(automatico=automatico, manual=manual, nunca=nunca),
        parametros={},
    )


IDEMPOTENTE = _operacion(
    idempotente=True, automatico=("409", "SII_ERROR_CXN"), manual=("ERROR_GENERAL",), nunca=("CERT_REVOCADO",)
)
DESCARGAR = _operacion(
    ident="caf_v1_descargar",
    idempotente=False,
    automatico=("409", "429"),
    manual=("CAF_UNKNOWN",),
    nunca=("CERT_REVOCADO",),
)
ANULACION_MASIVA = _operacion(ident="caf_v1_anulacion_masiva_anular", idempotente=False, irreversible=True)
ANULAR = _operacion(ident="caf_v1_anular", idempotente=True, irreversible=True, automatico=("409", "429"))


def _error(status: int, cabeceras: Mapping[str, str] | None = None, cuerpo: str = "") -> ErrorDeApi:
    return clasificar(operacion="op", status=status, cabeceras=cabeceras or {}, cuerpo=cuerpo.encode())


def _espera(
    op: Operacion,
    resultado: ErrorDeApi | ErrorDeConexion | FallaDeRed,
    *,
    intento: int = 1,
    max_reintentos: int = 2,
    espera_maxima_ms: int = 30000,
    azar: float = 0.5,
) -> int | None:
    return espera_antes_de_reintentar(
        operacion=op,
        resultado=resultado,
        intento=intento,
        max_reintentos=max_reintentos,
        espera_maxima_ms=espera_maxima_ms,
        azar=lambda: azar,
    )


RED = FallaDeRed(tiempo_agotado=False, pudo_enviarse=True)
TIEMPO_AGOTADO = FallaDeRed(tiempo_agotado=True, pudo_enviarse=True)
NO_SE_ENVIO = FallaDeRed(tiempo_agotado=False, pudo_enviarse=False)


# Regla 1


@pytest.mark.parametrize(
    "resultado",
    [RED, TIEMPO_AGOTADO, NO_SE_ENVIO, ErrorDeConexion(operacion="op", tiempo_agotado=True)],
    ids=["red", "tiempo agotado", "no se envió", "ErrorDeConexion"],
)
def test_regla_1_sin_respuesta_solo_lo_idempotente(resultado: FallaDeRed | ErrorDeConexion) -> None:
    assert _espera(IDEMPOTENTE, resultado) == 500
    assert _espera(ANULAR, resultado) == 500
    assert _espera(DESCARGAR, resultado) is None
    assert _espera(ANULACION_MASIVA, resultado) is None


def test_regla_1_un_504_sin_codigo_solo_lo_idempotente() -> None:
    assert _espera(IDEMPOTENTE, _error(504)) == 500
    assert _espera(DESCARGAR, _error(504)) is None
    assert _espera(DESCARGAR, _error(504), max_reintentos=10, espera_maxima_ms=10**9) is None


def test_un_504_con_codigo_lo_decide_su_codigo() -> None:
    error = _error(504, {"X-Codigo-Error": "SII_ERROR_CXN"}, "SII_ERROR_CXN:x")
    assert _espera(IDEMPOTENTE, error) == 500
    assert _espera(DESCARGAR, error) is None


# Regla 2


def test_regla_2_un_409_sin_codigo_espera_60_s_mas_hasta_10_al_azar() -> None:
    assert _espera(DESCARGAR, _error(409)) is None  # por omisión, la espera supera 30000
    assert _espera(DESCARGAR, _error(409), espera_maxima_ms=70000, azar=0.25) == 62500
    assert _espera(ANULACION_MASIVA, _error(409), espera_maxima_ms=70000, azar=0.0) == 60000


# Regla 3


def test_regla_3_un_codigo_manual_o_nunca_no_se_reintenta() -> None:
    assert _espera(IDEMPOTENTE, _error(500, {"X-Codigo-Error": "ERROR_GENERAL", "X-Reintentable": "si"})) is None
    assert _espera(IDEMPOTENTE, _error(500, {"X-Codigo-Error": "CERT_REVOCADO"})) is None
    assert _espera(IDEMPOTENTE, _error(500, {}, "CERT_REVOCADO:x")) is None


# Regla 4


def test_regla_4_un_codigo_automatico() -> None:
    assert _espera(IDEMPOTENTE, _error(500, {"X-Codigo-Error": "SII_ERROR_CXN"})) == 500
    assert _espera(IDEMPOTENTE, _error(500, {}, "SII_ERROR_CXN:x")) == 500


def test_regla_4_un_429_sin_codigo_se_reintenta_aunque_no_sea_idempotente() -> None:
    assert _espera(DESCARGAR, _error(429)) == 500
    assert _espera(DESCARGAR, _error(429, {"X-Codigo-Error": "CAF_REQUEST_IN_PROGRESS"})) == 500


def test_regla_4_un_409_con_codigo_lo_decide_su_codigo() -> None:
    op = _operacion(idempotente=True, automatico=("409",))
    assert _espera(op, _error(409, {"X-Codigo-Error": "CERT_EN_PROCESO"})) is None
    assert _espera(op, _error(409, {"X-Codigo-Error": "CERT_EN_PROCESO", "X-Reintentable": "si"})) == 500


@pytest.mark.parametrize(
    ("valor", "espera"),
    [
        ("2", 2000),
        (" 3 ", 3000),
        ("0", 0),
        ("1.5", 500),
        ("Wed, 21 Oct 2026 07:28:00 GMT", 500),
        ("-1", 500),
        ("\u00a05\ufeff", 5000),
        ("٣", 500),
        ("³", 500),
        ("+2", 500),
        ("", 500),
        ("0002", 2000),
    ],
)
def test_retry_after_en_segundos_enteros_ascii(valor: str, espera: int) -> None:
    error = _error(500, {"X-Codigo-Error": "SII_ERROR_CXN", "Retry-After": valor})
    assert _espera(IDEMPOTENTE, error) == espera


def test_un_retry_after_mayor_que_la_espera_maxima_no_se_reintenta() -> None:
    error = _error(500, {"X-Codigo-Error": "SII_ERROR_CXN", "Retry-After": "31"})
    assert _espera(IDEMPOTENTE, error) is None
    enorme = _error(500, {"X-Codigo-Error": "SII_ERROR_CXN", "Retry-After": "9" * 10000})
    assert _espera(IDEMPOTENTE, enorme, espera_maxima_ms=2**62) is None


def test_retry_after_ms() -> None:
    assert retry_after_ms(None) is None
    assert retry_after_ms("7") == 7000.0
    assert retry_after_ms("0" * 5000 + "1") == 1000.0
    assert retry_after_ms("1" * 5000) == math.inf


# Regla 5


def test_regla_5_un_codigo_no_listado_con_x_reintentable_si_en_lo_idempotente() -> None:
    si = _error(500, {"X-Codigo-Error": "OTRO", "X-Reintentable": "si"})
    no = _error(500, {"X-Codigo-Error": "OTRO", "X-Reintentable": "no"})
    assert _espera(IDEMPOTENTE, si) == 500
    assert _espera(IDEMPOTENTE, no) is None
    assert _espera(DESCARGAR, si) is None


# Regla 6


@pytest.mark.parametrize(
    "error",
    [_error(500), _error(401), _error(404, {}, '{"Message":"x"}'), _error(400, {}, "texto")],
    ids=["500 sin código", "401", "framework", "negocio sin código"],
)
def test_regla_6_lo_demas_no_se_reintenta(error: ErrorDeApi) -> None:
    assert _espera(IDEMPOTENTE, error) is None


# El 2xx que no es JSON


@pytest.mark.parametrize("op", [IDEMPOTENTE, DESCARGAR, _operacion(idempotente=True, automatico=("200", "409"))])
def test_un_2xx_no_json_nunca_se_reintenta(op: Operacion) -> None:
    error = error_2xx_no_json(operacion="op", status=200, cabeceras={"X-Reintentable": "si"}, texto="<html>")
    assert _espera(op, error, max_reintentos=10, espera_maxima_ms=10**9) is None


# Límites y esperas


def test_la_espera_dobla_desde_500_hasta_el_tope_de_8000() -> None:
    esperas = [_espera(IDEMPOTENTE, RED, intento=i, max_reintentos=10) for i in range(1, 8)]
    assert esperas == [500, 1000, 2000, 4000, 8000, 8000, 8000]


@pytest.mark.parametrize(("azar", "espera"), [(0.0, 750), (0.5, 1000), (0.999999, 1250)])
def test_la_espera_por_un_factor_entre_075_y_125(azar: float, espera: int) -> None:
    assert _espera(IDEMPOTENTE, RED, intento=2, azar=azar) == espera


def test_redondea_la_media_hacia_arriba() -> None:
    # 500 · (0,75 + 0,5 · 0,001) = 375,25; 500 · 0,751 = 375,5 → 376, como `round()` de PHP.
    assert _espera(IDEMPOTENTE, RED, azar=0.002) == 376


def test_max_reintentos() -> None:
    assert _espera(IDEMPOTENTE, RED, intento=2, max_reintentos=2) == 1000
    assert _espera(IDEMPOTENTE, RED, intento=3, max_reintentos=2) is None
    assert _espera(IDEMPOTENTE, RED, intento=1, max_reintentos=0) is None


def test_un_intento_enorme_no_desborda() -> None:
    assert _espera(IDEMPOTENTE, RED, intento=10**6, max_reintentos=10**7) == 8000


@given(
    op=st.sampled_from([IDEMPOTENTE, DESCARGAR, ANULACION_MASIVA, ANULAR]),
    status=st.sampled_from([200, 400, 401, 404, 409, 429, 500, 502, 503, 504]),
    codigo=st.sampled_from([None, "SII_ERROR_CXN", "ERROR_GENERAL", "CERT_REVOCADO", "OTRO", "CAF_UNKNOWN"]),
    reintentable=st.sampled_from([None, "si", "no", "desconocido"]),
    retry_after=st.none() | st.text(max_size=6),
    intento=st.integers(1, 12),
    max_reintentos=st.integers(0, 10),
    espera_maxima_ms=st.integers(0, 120000),
    azar=st.floats(0, 1, exclude_max=True),
)
def test_la_espera_nunca_supera_los_limites(
    *,
    op: Operacion,
    status: int,
    codigo: str | None,
    reintentable: str | None,
    retry_after: str | None,
    intento: int,
    max_reintentos: int,
    espera_maxima_ms: int,
    azar: float,
) -> None:
    cabeceras: dict[str, str] = {}
    if codigo is not None:
        cabeceras["X-Codigo-Error"] = codigo
    if reintentable is not None:
        cabeceras["X-Reintentable"] = reintentable
    if retry_after is not None:
        cabeceras["Retry-After"] = retry_after
    resultado: ErrorDeApi = (
        error_2xx_no_json(operacion="op", status=status, cabeceras=cabeceras, texto="x")
        if status == 200
        else _error(status, cabeceras)
    )
    espera = _espera(
        op, resultado, intento=intento, max_reintentos=max_reintentos, espera_maxima_ms=espera_maxima_ms, azar=azar
    )
    if espera is not None:
        assert 0 <= espera <= espera_maxima_ms
        assert intento <= max_reintentos
        assert status != 200
        assert op.idempotente or status in (409, 429)
