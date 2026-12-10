"""Los bordes que la mutación encontró sin prueba (mutation.yml; CONTRIBUTING.md, «La mutación»).

Cada prueba fija un límite exacto: el último valor que entra y el primero que no. Las demás pruebas ejercitaban la
regla, pero no su borde, y una comparación `<=` cambiada por `<` pasaba.
"""

from __future__ import annotations

import json
import math
from datetime import UTC, datetime, tzinfo

import pytest

from enrolamiento import ErrorDeFirma, ErrorDeFramework, webhooks
from enrolamiento._nucleo import validacion
from enrolamiento._nucleo.clasificador import MENSAJE_SIN_TEXTO, clasificar
from enrolamiento._nucleo.json_ import leer_json_utf8_estricto
from enrolamiento._nucleo.operacion import Operacion, Reintentable
from enrolamiento._nucleo.reintentos import espera_antes_de_reintentar, retry_after_ms
from enrolamiento._nucleo.validacion import Rechazo
from enrolamiento.transporte import FallaDeRed

# --- El cuerpo firmado de un webhook: los rangos de surrogates, en sus bordes ---


@pytest.mark.parametrize(
    ("escapes", "es_json"),
    [
        ("\\ud7ff", True),  # justo antes de los surrogates
        ("\\ue000", True),  # justo después
        ("\\udc00", False),  # el primer bajo, suelto
        ("\\udfff", False),  # el último bajo, suelto
        ("\\udbff", False),  # el último alto, suelto
        ("\\ud800\\udc00", True),  # el primer par
        ("\\udbff\\udfff", True),  # el último par
        ("\\ud800\\ue000", False),  # un alto seguido de algo que no es un bajo
        ("\\ud800\\udc00\\ud800", False),  # un par y después un alto suelto: se sigue mirando tras el par
        ("\\ud800\\udc00\\udc00", False),  # un par y después un bajo suelto
        ("\\n\\ud800", False),  # otro escape antes no cuenta como unidad
    ],
)
def test_los_bordes_de_los_surrogates_en_el_cuerpo_firmado(escapes: str, es_json: bool) -> None:
    cuerpo = ('{"a":"' + escapes + '"}').encode()

    leido, valor = leer_json_utf8_estricto(cuerpo)

    assert leido is es_json
    assert (valor is not None) is es_json
    if es_json:
        assert valor == json.loads(cuerpo)


# --- Reintentos ---


def _operacion(*, idempotente: bool = True, automatico: tuple[str, ...] = ("409", "299", "300")) -> Operacion:
    return Operacion(
        id="op",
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
        irreversible=False,
        ambiente="no",
        ambiente_obligatorio=False,
        query_fija={},
        reintentable=Reintentable(automatico=automatico, manual=(), nunca=()),
        parametros={},
    )


def test_una_espera_igual_al_tope_se_cumple() -> None:
    falla = FallaDeRed(tiempo_agotado=True, pudo_enviarse=True)

    # El primer retroceso con azar 0,5 es exactamente 500 ms.
    def espera(tope: int) -> int | None:
        return espera_antes_de_reintentar(
            operacion=_operacion(),
            resultado=falla,
            intento=1,
            max_reintentos=2,
            espera_maxima_ms=tope,
            azar=lambda: 0.5,
        )

    assert espera(500) == 500
    assert espera(499) is None


@pytest.mark.parametrize(("status", "se_reintenta"), [(299, False), (300, True)])
def test_el_borde_de_los_2xx(status: int, se_reintenta: bool) -> None:
    """Un 2xx nunca se reintenta, aunque la operación liste su status; el 300 ya no es 2xx."""
    error = clasificar(operacion="op", status=status, cabeceras={"Retry-After": "1"}, cuerpo=b"x")

    espera = espera_antes_de_reintentar(
        operacion=_operacion(), resultado=error, intento=1, max_reintentos=2, espera_maxima_ms=30000, azar=lambda: 0.5
    )

    assert (espera == 1000) is se_reintenta
    assert (espera is None) is not se_reintenta


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        ("9" * 15, float("9" * 15) * 1000),  # el último largo que se convierte
        ("1" + "0" * 15, math.inf),  # 16 dígitos significativos
        ("0" * 20 + "9" * 15, float("9" * 15) * 1000),  # los ceros de la izquierda no cuentan
        ("0" * 20 + "1" + "0" * 15, math.inf),
    ],
)
def test_el_borde_de_los_digitos_de_retry_after(valor: str, esperado: float) -> None:
    assert retry_after_ms(valor) == esperado


# --- Validación ---


@pytest.mark.parametrize(
    ("a", "b", "esperado"),
    [
        ("ambiente", "ambiente", False),  # igual no es una edición
        ("ambiente", "ambiete", True),  # falta una letra
        ("ambiete", "ambiente", True),  # sobra una letra
        ("ambiente", "anbiente", True),  # una letra cambiada
        ("ambiente", "ambientx", True),  # la última cambiada
        ("ambiente", "xmbiente", True),  # la primera cambiada
        ("ambiente", "mbiente", True),  # falta la primera
        ("ambiente", "ambient", True),  # falta la última
        ("ambiente", "ambien", False),  # faltan dos
        ("ambiente", "anbienre", False),  # dos cambiadas
        ("ambiente", "amiete", False),  # faltan dos, separadas
        ("abc", "axbx", False),  # sobra una y otra cambiada
        ("axbx", "abc", False),
        ("ab", "ba", False),  # dos cambiadas, contiguas
    ],
)
def test_a_una_edicion(a: str, b: str, esperado: bool) -> None:
    assert validacion.a_una_edicion(a, b) is esperado


def test_el_nombre_en_el_mensaje_se_corta_despues_de_40() -> None:
    assert validacion.nombre_para_mensaje("x" * 40) == "x" * 40
    assert validacion.nombre_para_mensaje("x" * 41) == "x" * 40 + "…"


@pytest.mark.parametrize(
    ("valor", "descripcion"),
    [
        (None, "None"),
        ("", "un texto de 0 caracteres"),
        ("a", "un texto de 1 carácter"),
        ("ab", "un texto de 2 caracteres"),
        ([1], "una lista"),
        ({"a": 1}, "un dict"),
    ],
)
def test_describir(valor: object, descripcion: str) -> None:
    assert validacion.describir(valor) == descripcion


@pytest.mark.parametrize(
    ("recibidas", "inicio"),
    [
        (["x"], "op: no existe la opción de la llamada `x`."),
        (["x", "y"], "op: no existen las opciones de la llamada `x`, `y`."),
    ],
)
def test_las_opciones_desconocidas_en_singular_y_plural(recibidas: list[str], inicio: str) -> None:
    with pytest.raises(Rechazo) as rechazo:
        validacion.rechazar_opciones_desconocidas("op", " de la llamada", recibidas, ("timeout_ms", "cabeceras"))

    assert rechazo.value.mensaje == (
        f"{inicio} Las opciones de la llamada son: `timeout_ms`, `cabeceras`. Los nombres distinguen mayúsculas y "
        "minúsculas."
    )


@pytest.mark.parametrize(
    ("caracter", "valida"),
    [("\x20", False), ("\x21", True), ("\x7e", True), ("\x7f", False)],
)
def test_los_bordes_de_los_caracteres_de_url_base(caracter: str, valida: bool) -> None:
    url = "https://api.enrolamiento.cl/" + caracter
    if valida:
        assert validacion.url_base("op", url) == url.rstrip("/")
    else:
        with pytest.raises(Rechazo):
            validacion.url_base("op", url)


def test_url_base_quita_solo_las_barras_finales() -> None:
    assert validacion.url_base("op", "https://api.enrolamiento.cl/v1//") == "https://api.enrolamiento.cl/v1"
    assert validacion.url_base("op", "https://api.enrolamiento.cl/X") == "https://api.enrolamiento.cl/X"


def test_una_cabecera_en_none_no_corta_las_siguientes() -> None:
    assert validacion.cabeceras("op", {"X-Uno": None, "X-Dos": "2", "X-Tres": None, "X-Cuatro": "4"}) == [
        ("X-Dos", "2"),
        ("X-Cuatro", "4"),
    ]


def test_los_mensajes_nombran_la_opcion_y_el_valor_recibido() -> None:
    with pytest.raises(Rechazo) as rechazo:
        validacion.entero("op", "timeout_ms", "65000", 1, 10)

    assert (
        rechazo.value.mensaje == "op: `timeout_ms` debe ser un entero de 1 a 10; se recibió un texto de 5 caracteres."
    )


# --- Clasificador ---


def test_un_message_en_blanco_del_framework_es_el_mensaje_por_omision() -> None:
    error = clasificar(operacion="op", status=400, cabeceras={}, cuerpo=b'{"Message":"  "}')

    assert isinstance(error, ErrorDeFramework)
    assert error.mensaje == MENSAJE_SIN_TEXTO


# --- Webhooks: el último día de cada mes y los milisegundos de la fecha que firma ---


@pytest.mark.parametrize(
    ("fecha", "es_fecha"),
    [
        ("2028-02-29T00:00:00Z", True),  # bisiesto
        ("2028-02-30T00:00:00Z", False),
        ("2026-02-28T00:00:00Z", True),
        ("2026-02-29T00:00:00Z", False),
        ("2026-01-31T00:00:00Z", True),
        ("2026-01-32T00:00:00Z", False),
        ("2026-04-30T00:00:00Z", True),
        ("2026-04-31T00:00:00Z", False),
    ],
)
def test_el_ultimo_dia_de_cada_mes_en_la_fecha_de_un_webhook(fecha: str, es_fecha: bool) -> None:
    cuerpo = b'{"id":"evt_1","evento":"certificacion.finalizada"}'
    cabeceras = webhooks.firmar(cuerpo, "secreto", fecha)
    instante = int(datetime.fromisoformat(fecha[:10]).replace(tzinfo=UTC).timestamp() * 1000) if es_fecha else 0

    if es_fecha:
        assert webhooks.verificar(cuerpo, cabeceras, secreto="secreto", ahora=instante)["id"] == "evt_1"
    else:
        with pytest.raises(ErrorDeFirma, match="no es una fecha legible"):
            webhooks.verificar(cuerpo, cabeceras, secreto="secreto", ahora=instante)


def test_firmar_sin_fecha_pone_los_milisegundos_de_ahora(monkeypatch: pytest.MonkeyPatch) -> None:
    class Reloj(datetime):
        @classmethod
        def now(cls, tz: tzinfo | None = None) -> Reloj:
            return cls(2026, 11, 30, 12, 0, 0, 999999, tzinfo=tz)

    monkeypatch.setattr("enrolamiento.webhooks.datetime", Reloj)

    assert webhooks.firmar(b"{}", "secreto")["X-Enrolamiento-Fecha"] == "2026-11-30T12:00:00.999Z"
