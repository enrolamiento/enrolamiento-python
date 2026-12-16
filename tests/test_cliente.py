"""`ClienteEnrolamiento` y su ejecutor: opciones, armado del pedido, transporte, reintentos e hilos."""

# pyright: reportPrivateUsage=false
# (las pruebas crean el cliente con `_para_pruebas`)

from __future__ import annotations

import copy
import math
import pickle
import threading
from collections.abc import Callable, Sequence
from typing import Any, cast

import pytest

import enrolamiento
from enrolamiento import (
    ClienteEnrolamiento,
    EnrolamientoError,
    ErrorDeApi,
    ErrorDeConexion,
    ErrorDeConfiguracion,
    ErrorDeTiempoAgotado,
)
from enrolamiento._generated.grupos import GruposDelCliente
from enrolamiento._nucleo import ejecutor as modulo_ejecutor
from enrolamiento._nucleo import entorno
from enrolamiento._nucleo.pedido import numero_como_en_javascript
from enrolamiento.transporte import FallaDeRed, Respuesta

OK = Respuesta(status=200, cabeceras={}, cuerpo=b'{"ok":true}')
PFX: dict[str, Any] = {"Data": "cGZ4", "Contrasenna": "clave-de-prueba"}


class Falso:
    """Anota cada pedido y devuelve `respuestas` en orden (la última se repite); una excepción se lanza."""

    def __init__(self, *respuestas: Respuesta | BaseException) -> None:
        self.respuestas = list(respuestas) or [OK]
        self.pedidos: list[dict[str, Any]] = []

    def enviar(
        self, *, metodo: str, url: str, cabeceras: Sequence[tuple[str, str]], cuerpo: bytes | None, timeout_s: float
    ) -> Respuesta:
        self.pedidos.append(
            {"metodo": metodo, "url": url, "cabeceras": dict(cabeceras), "cuerpo": cuerpo, "timeout_s": timeout_s}
        )
        respuesta = self.respuestas[min(len(self.pedidos), len(self.respuestas)) - 1]
        if isinstance(respuesta, BaseException):
            raise respuesta
        return respuesta


def cliente(transporte: Falso | None = None, **opciones: Any) -> ClienteEnrolamiento:  # noqa: ANN401
    opciones.setdefault("usuario", "u")
    opciones.setdefault("apikey", "k")
    return ClienteEnrolamiento._para_pruebas(
        transporte=transporte or Falso(), dormir=lambda _ms: None, azar=lambda: 0.5, **opciones
    )


def error_de(funcion: Callable[..., object], *args: object, **kwargs: object) -> EnrolamientoError:
    error: EnrolamientoError | None = None
    try:
        funcion(*args, **kwargs)
    except EnrolamientoError as e:
        error = e
    if error is None:
        pytest.fail("no lanzó")
    assert error.__cause__ is None
    assert error.__context__ is None
    return error


# ----------------------------------------------------------------------------------------------------------------
# La forma pública
# ----------------------------------------------------------------------------------------------------------------


def test_las_constantes_de_clase() -> None:
    assert ClienteEnrolamiento.VERSION == enrolamiento.VERSION
    assert ClienteEnrolamiento.VERSION_DEL_CONTRATO == enrolamiento.VERSION_DEL_CONTRATO == "1.23.0"
    assert ClienteEnrolamiento.URL_DEL_SANDBOX == "https://sandbox.enrolamiento.cl"


def test_los_miembros_publicos_son_los_grupos_y_las_constantes() -> None:
    publicos = {n for n in dir(ClienteEnrolamiento) if not n.startswith("_")}
    grupos = {n for n in dir(GruposDelCliente) if not n.startswith("_")}
    assert publicos - grupos == {"VERSION", "VERSION_DEL_CONTRATO", "URL_DEL_SANDBOX"}


def test_el_paquete_exporta_lo_de_la_forma_publica() -> None:
    for nombre in ("ClienteEnrolamiento", "OpcionesDeLlamada", "VERSION", "VERSION_DEL_CONTRATO", "Ambiente"):
        assert nombre in enrolamiento.__all__
    assert enrolamiento.webhooks.verificar is not None
    assert enrolamiento.transporte.Respuesta is Respuesta
    for nombre in enrolamiento.__all__:
        assert hasattr(enrolamiento, nombre)


def test_no_tiene_dict_ni_se_copia_ni_se_serializa() -> None:
    c = cliente()
    with pytest.raises(TypeError):
        vars(c)
    for accion in (copy.copy, copy.deepcopy, pickle.dumps):
        e = error_de(accion, c)
        assert isinstance(e, ErrorDeConfiguracion)
    with pytest.raises(ErrorDeConfiguracion):
        pickle.dumps(c.caf)


def test_repr_no_muestra_credenciales_ni_valores_ni_una_url_propia() -> None:
    c = cliente(apikey="apikey-secreta", ambiente=0, cabeceras={"X-Token": "token-secreto"}, url_base="https://h.local")
    texto = repr(c)
    assert "apikey-secreta" not in texto
    assert "token-secreto" not in texto
    assert "h.local" not in texto
    assert "X-Token" in texto
    assert "[otra]" in texto
    assert "ambiente=0" in texto
    sandbox = cliente(url_base=ClienteEnrolamiento.URL_DEL_SANDBOX)
    assert "sandbox.enrolamiento.cl" in repr(sandbox)


def test_los_grupos_son_de_solo_lectura() -> None:
    c = cliente()
    with pytest.raises(AttributeError):
        c.caf = c.caf  # type: ignore[misc]


# ----------------------------------------------------------------------------------------------------------------
# Opciones del cliente
# ----------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("opciones", "nombra"),
    [
        ({"ambiente": True}, "ambiente"),
        ({"ambiente": 1.0}, "ambiente"),
        ({"ambiente": "0"}, "ambiente"),
        ({"ambiente": 2}, "ambiente"),
        ({"timeout_ms": 0}, "timeout_ms"),
        ({"timeout_ms": True}, "timeout_ms"),
        ({"timeout_ms": 1.5}, "timeout_ms"),
        ({"timeout_ms": 2147483648}, "timeout_ms"),
        ({"max_reintentos": 11}, "max_reintentos"),
        ({"max_reintentos": -1}, "max_reintentos"),
        ({"espera_maxima_ms": -1}, "espera_maxima_ms"),
        ({"espera_maxima_ms": None}, "espera_maxima_ms"),
        ({"usuario": 5}, "usuario"),
        ({"apikey": b"k"}, "apikey"),
        ({"apikey": "a\ud800"}, "apikey"),
        ({"url_base": "http://api.enrolamiento.cl"}, "https"),
        ({"url_base": "https://u:p@api.enrolamiento.cl"}, "credenciales"),
        ({"url_base": "https://api.enrolamiento.cl?x=1"}, "query"),
        ({"url_base": "https://api.enrolamiento.cl#f"}, "fragmento"),
        ({"url_base": "api.enrolamiento.cl"}, "absoluta"),
        ({"url_base": "https://api enrolamiento.cl"}, "absoluta"),
        ({"url_base": "https://[::1"}, "absoluta"),
        ({"url_base": "https://h:puerto"}, "absoluta"),
        ({"url_base": ""}, "absoluta"),
        ({"url_base": 5}, "url_base"),
        ({"cabeceras": [("X-A", "1")]}, "cabeceras"),
        ({"cabeceras": {"X A": "1"}}, "nombres"),
        ({"cabeceras": {"X-A": "a\r\nb"}}, "X-A"),
        ({"cabeceras": {"X-A": 1}}, "X-A"),
        ({"transporte": object()}, "transporte"),
    ],
)
def test_una_opcion_que_no_sirve(opciones: dict[str, Any], nombra: str) -> None:
    e = error_de(ClienteEnrolamiento, **({"usuario": "u", "apikey": "k"} | opciones))
    assert isinstance(e, ErrorDeConfiguracion)
    assert str(e).startswith("ClienteEnrolamiento: ")
    assert nombra in str(e)


def test_las_opciones_validas() -> None:
    for url in ("http://localhost:8080/", "http://127.0.0.1", "http://[::1]:9", "HTTPS://api.enrolamiento.cl/base/"):
        ClienteEnrolamiento(url_base=url)
    c = cliente(Falso(), url_base="https://api.enrolamiento.cl/base/", cabeceras={"X-Nula": None})
    c.certificaciones.v1.stats()


def test_un_url_base_con_prefijo_lo_conserva() -> None:
    t = Falso()
    cliente(t, url_base="https://h.example/pre/").certificaciones.v1.stats()
    assert t.pedidos[0]["url"] == "https://h.example/pre/v1/certificaciones/stats"


# ----------------------------------------------------------------------------------------------------------------
# Credenciales del entorno y transporte por omisión
# ----------------------------------------------------------------------------------------------------------------


def test_las_credenciales_del_entorno_se_leen_en_el_primer_pedido(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENROLAMIENTO_USUARIO", raising=False)
    monkeypatch.delenv("ENROLAMIENTO_APIKEY", raising=False)
    t = Falso()
    c = ClienteEnrolamiento._para_pruebas(transporte=t)
    monkeypatch.setenv("ENROLAMIENTO_USUARIO", "usuario-env")
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "apikey-env")
    c.certificaciones.v1.stats()
    assert t.pedidos[0]["cabeceras"]["Authorization"] == "Basic dXN1YXJpby1lbnY6YXBpa2V5LWVudg=="
    # Una sola vez: cambiar el entorno después no cambia el cliente.
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "otra")
    c.certificaciones.v1.stats()
    assert t.pedidos[1]["cabeceras"]["Authorization"] == t.pedidos[0]["cabeceras"]["Authorization"]


def test_sin_credenciales_no_envia_y_vuelve_a_intentar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ENROLAMIENTO_USUARIO", raising=False)
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "")
    t = Falso()
    c = ClienteEnrolamiento._para_pruebas(transporte=t)
    e = error_de(c.certificaciones.v1.stats)
    assert isinstance(e, ErrorDeConfiguracion)
    assert "ENROLAMIENTO_USUARIO" in str(e)
    assert t.pedidos == []
    monkeypatch.setenv("ENROLAMIENTO_USUARIO", "u")
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "k")
    c.certificaciones.v1.stats()
    assert len(t.pedidos) == 1


def test_una_credencial_vacia_en_las_opciones_no_se_completa_del_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "k")
    t = Falso()
    c = ClienteEnrolamiento._para_pruebas(transporte=t, usuario="u", apikey="")
    assert isinstance(error_de(c.certificaciones.v1.stats), ErrorDeConfiguracion)
    assert t.pedidos == []


def test_un_valor_del_entorno_que_no_se_codifica_cuenta_como_que_falta(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENROLAMIENTO_USUARIO", "u")

    def leer(nombre: str) -> str:
        return "\ud800" if "APIKEY" in nombre else "u"

    monkeypatch.setattr(entorno, "leer", leer)
    c = ClienteEnrolamiento._para_pruebas(transporte=Falso())
    assert isinstance(error_de(c.certificaciones.v1.stats), ErrorDeConfiguracion)


def test_crear_el_cliente_no_lee_el_entorno_ni_crea_el_transporte(monkeypatch: pytest.MonkeyPatch) -> None:
    leidas: list[str] = []
    monkeypatch.setattr(entorno, "leer", leidas.append)
    creados: list[int] = []

    def crear() -> Falso:
        creados.append(1)
        return Falso()

    monkeypatch.setattr(modulo_ejecutor, "TransporteUrllib", crear)
    c = ClienteEnrolamiento(ambiente=0)
    assert leidas == []
    assert creados == []
    error_de(c.certificaciones.v1.stats)
    assert leidas == ["ENROLAMIENTO_USUARIO", "ENROLAMIENTO_APIKEY"]


def test_un_transporte_por_omision_que_no_se_crea(monkeypatch: pytest.MonkeyPatch) -> None:
    def falla() -> object:
        raise OSError("certificados")

    monkeypatch.setattr(modulo_ejecutor, "TransporteUrllib", falla)
    e = error_de(ClienteEnrolamiento(usuario="u", apikey="k").certificaciones.v1.stats)
    assert isinstance(e, ErrorDeConfiguracion)
    assert "transporte" in str(e)


def test_el_primer_pedido_desde_32_hilos_crea_un_solo_transporte(monkeypatch: pytest.MonkeyPatch) -> None:
    creados: list[Falso] = []
    candado = threading.Lock()

    def crear() -> Falso:
        with candado:
            creados.append(Falso())
            return creados[-1]

    monkeypatch.setattr(modulo_ejecutor, "TransporteUrllib", crear)
    monkeypatch.setenv("ENROLAMIENTO_USUARIO", "u")
    monkeypatch.setenv("ENROLAMIENTO_APIKEY", "k")
    c = ClienteEnrolamiento(ambiente=0)
    barrera = threading.Barrier(32)
    errores: list[BaseException] = []

    def llamar() -> None:
        try:
            barrera.wait()
            c.caf.listar(rut="11111111-1", tipoDocumento=33)
        except BaseException as e:  # noqa: BLE001 — se informa en la prueba
            errores.append(e)

    hilos = [threading.Thread(target=llamar) for _ in range(32)]
    for hilo in hilos:
        hilo.start()
    for hilo in hilos:
        hilo.join()
    assert errores == []
    assert len(creados) == 1
    assert len(creados[0].pedidos) == 32


# ----------------------------------------------------------------------------------------------------------------
# El pedido
# ----------------------------------------------------------------------------------------------------------------


def test_el_pedido_completo() -> None:
    t = Falso()
    datos: object = cliente(t, ambiente=0, cabeceras={"User-Agent": "mi-erp/2.3", "X-Traza": "t1"}).caf.descargar(
        rut="11111111-1", tipoDocumento=33, cantidad=10, consultar_sii="forzar", ultimoFolio=5, **PFX
    )
    assert datos == {"ok": True}
    pedido = t.pedidos[0]
    assert pedido["metodo"] == "POST"
    assert pedido["url"] == "https://api.enrolamiento.cl/v1/caf/11111111-1/descargar/33/10?ultimoFolio=5&ambiente=0"
    assert pedido["cuerpo"] == b'{"Data":"cGZ4","Contrasenna":"clave-de-prueba"}'
    assert pedido["timeout_s"] == 65.0
    assert pedido["cabeceras"] == {
        "Accept": "application/json",
        "X-Traza": "t1",
        "X-Consultar-Sii": "forzar",
        "User-Agent": f"enrolamiento-python/{enrolamiento.VERSION} mi-erp/2.3",
        "Content-Type": "application/json",
        "Authorization": "Basic dTpr",
    }


def test_authorization_de_las_cabeceras_se_descarta_y_la_llamada_gana() -> None:
    t = Falso()
    c = cliente(t, cabeceras={"Authorization": "Bearer x", "X-A": "cliente", "Accept": "text/plain"})
    opciones: Any = {"cabeceras": {"x-a": "llamada", "X-B": None}}
    c.certificaciones.v1.stats(opciones=opciones)
    cabeceras = t.pedidos[0]["cabeceras"]
    assert cabeceras["Authorization"] == "Basic dTpr"
    assert cabeceras["x-a"] == "llamada"
    assert "X-A" not in cabeceras
    assert "X-B" not in cabeceras
    assert cabeceras["Accept"] == "text/plain"


def test_las_opciones_de_la_llamada() -> None:
    t = Falso(Respuesta(status=503, cabeceras={}, cuerpo=b""))
    c = cliente(t, timeout_ms=1000)
    error_de(c.certificaciones.v1.consultar, rut="1", opciones={"timeout_ms": 2500, "max_reintentos": 0})
    assert len(t.pedidos) == 1
    assert t.pedidos[0]["timeout_s"] == 2.5


@pytest.mark.parametrize(
    ("opciones", "nombra"),
    [
        ({"timeout_m": 5}, "¿quiso decir `timeout_ms`?"),
        ({"Cabeceras": {}}, "¿quiso decir `cabeceras`?"),
        ({"timeout_ms": 0}, "timeout_ms"),
        ({"max_reintentos": True}, "max_reintentos"),
        ({"cabeceras": "X-A: 1"}, "cabeceras"),
        ({"cabeceras": {"User-Agent": "a\x7fb"}}, "User-Agent"),
        ({"cabeceras": {"X-A": "€"}}, "X-A"),
        (["timeout_ms"], "opciones"),
    ],
)
def test_opciones_de_la_llamada_que_no_sirven(opciones: object, nombra: str) -> None:
    t = Falso()
    e = error_de(cliente(t).certificaciones.v1.consultar, rut="1", opciones=opciones)
    assert isinstance(e, ErrorDeConfiguracion)
    assert nombra in str(e)
    assert t.pedidos == []


@pytest.mark.parametrize(
    ("params", "nombra"),
    [
        ({"rut": "1", "ambiente": 0}, "`ambiente`"),
        ({"ruts": "1"}, "¿quiso decir `rut`?"),
        ({"rut": "1", "\x00" + "x" * 50: 1}, "x" * 40 + "…"),
        ({"rut": "1", "\ud800": 1}, "`�`"),
        ({"rut": ["1"]}, "una lista"),
        ({"rut": {"a": 1}}, "un dict"),
        ({"rut": object()}, "un objeto object"),
        ({"rut": math.nan}, "float nan"),
        ({"rut": b"1"}, "bytes"),
        ({"rut": "."}, '"."'),
        ({"rut": "a\ud800"}, "surrogate"),
    ],
)
def test_parametros_que_no_sirven(params: dict[str, object], nombra: str) -> None:
    t = Falso()
    e = error_de(cliente(t).certificaciones.v1.consultar, **params)
    assert isinstance(e, ErrorDeConfiguracion)
    assert nombra in str(e), str(e)
    assert t.pedidos == []


@pytest.mark.parametrize("valor", [None, ""])
def test_un_requerido_que_falta(valor: object) -> None:
    t = Falso()
    e = error_de(
        cliente(t, ambiente=0).certificaciones.v1.actualizar_casillas_intercambio,
        rut="1",
        correoContactoEmpresa="a@b.cl",
        correoContactoSii=valor,
        **PFX,
    )
    assert "`correoContactoSii`" in str(e)
    assert t.pedidos == []


def test_un_surrogate_suelto_en_el_cuerpo_no_envia_nada() -> None:
    t = Falso()
    e = error_de(cliente(t, ambiente=0).caf.listar, rut="1", tipoDocumento=33, Data="a\udcff", Contrasenna="x")
    assert isinstance(e, ErrorDeConfiguracion)
    assert "surrogate" in str(e)
    assert t.pedidos == []


@pytest.mark.parametrize("valor", [math.inf, {1, 2}, object()])
def test_un_cuerpo_que_no_es_json(valor: object) -> None:
    t = Falso()
    e = error_de(cliente(t, ambiente=0).caf.listar, rut="1", tipoDocumento=33, Data=valor)
    assert "no se pudo convertir el cuerpo" in str(e)
    assert t.pedidos == []


def test_un_valor_ajeno_que_falla_al_armar_da_un_texto_fijo() -> None:
    class Raro(str):
        __slots__ = ()

        def __eq__(self, otro: object) -> bool:
            raise RuntimeError("valor-secreto")

        __hash__ = str.__hash__

    t = Falso()
    e = error_de(cliente(t).certificaciones.v1.consultar, rut=Raro("x"))
    assert "no se pudo armar el pedido" in str(e)
    assert "valor-secreto" not in str(e)


def test_un_parametro_de_cabecera_debe_ser_texto() -> None:
    t = Falso()
    e = error_de(cliente(t, ambiente=0).caf.descargar, rut="1", tipoDocumento=33, cantidad=1, consultar_sii=True)
    assert "`consultar_sii` (va en una cabecera)" in str(e)


def test_la_query_y_la_ruta_como_en_node() -> None:
    t = Falso()
    c = cliente(t, ambiente=1)
    c.caf.anulacion_masiva_anular(
        rut="a b+ñ~", tipoDocumento=33, folioInicial=cast("int", 1.0), folioFinal=2, mensaje="x y~*'", **PFX
    )
    url = t.pedidos[0]["url"]
    assert "/v1/caf/a%20b%2B%C3%B1~/anulacion-masiva/33/anular/1/2?" in url
    assert url.endswith("?mensaje=x+y%7E*%27&ambiente=1")


def test_portabilidad_estado_es_un_get_con_el_rut_en_la_query_y_sin_ambiente() -> None:
    cuerpo = b'{"rut":"11111111-1","paso":6,"pantalla":"respaldando","finalizada":false,"siguiente_consulta_en":60}'
    t = Falso(Respuesta(status=200, cabeceras={}, cuerpo=cuerpo))
    estado = cliente(t, ambiente=1).portabilidad.estado(rut="11.111.111-1")
    assert estado is not None
    assert estado.get("pantalla") == "respaldando"
    assert estado.get("siguiente_consulta_en") == 60
    pedido = t.pedidos[0]
    assert pedido["metodo"] == "GET"
    assert pedido["url"] == "https://api.enrolamiento.cl/v1/portabilidad/estado?rut=11.111.111-1"
    assert pedido["cuerpo"] is None
    assert "Content-Type" not in pedido["cabeceras"]


def test_portabilidad_estado_se_repite_tras_una_falla_de_red() -> None:
    t = Falso(FallaDeRed(tiempo_agotado=True, pudo_enviarse=True), OK)
    assert cliente(t).portabilidad.estado(rut="11111111-1") == {"ok": True}
    assert len(t.pedidos) == 2


@pytest.mark.parametrize(
    ("numero", "texto"),
    [
        (1.0, "1"),
        (-2.0, "-2"),
        (0.0, "0"),
        (-0.0, "0"),
        (1.5, "1.5"),
        (100.0, "100"),
        (1e21, "1e+21"),
        (1e20, "100000000000000000000"),
        (123456789012345680000.0, "123456789012345680000"),
        (1.5e16, "15000000000000000"),
        (1e-6, "0.000001"),
        (1e-7, "1e-7"),
        (1.25e-7, "1.25e-7"),
        (0.1, "0.1"),
        (5e-324, "5e-324"),
        (1.7976931348623157e308, "1.7976931348623157e+308"),
    ],
)
def test_un_numero_como_string_de_javascript(numero: float, texto: str) -> None:
    assert numero_como_en_javascript(numero) == texto


# ----------------------------------------------------------------------------------------------------------------
# Transporte y reintentos
# ----------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "falla",
    [
        FallaDeRed(tiempo_agotado=False, pudo_enviarse=True),
        FallaDeRed(tiempo_agotado=True, pudo_enviarse=True),
        Respuesta(status=504, cabeceras={}, cuerpo=b"Gateway Timeout"),
    ],
    ids=["red", "tope vencido", "504 sin código"],
)
def test_caf_descargar_no_se_repite(falla: Respuesta | FallaDeRed) -> None:
    t = Falso(falla, OK)
    e = error_de(cliente(t, ambiente=0, max_reintentos=10).caf.descargar, rut="1", tipoDocumento=33, cantidad=10, **PFX)
    assert len(t.pedidos) == 1
    assert isinstance(e, (ErrorDeConexion, ErrorDeTiempoAgotado))


def test_lo_idempotente_se_repite_tras_una_falla_de_red() -> None:
    esperas: list[int] = []
    t = Falso(FallaDeRed(tiempo_agotado=False, pudo_enviarse=True), OK)
    c = ClienteEnrolamiento._para_pruebas(
        transporte=t, dormir=esperas.append, azar=lambda: 0.5, usuario="u", apikey="k"
    )
    assert c.certificaciones.v1.consultar(rut="1") == {"ok": True}
    assert len(t.pedidos) == 2
    assert esperas == [500]


@pytest.mark.parametrize(
    ("falla", "texto", "tiempo_agotado"),
    [
        (FallaDeRed(tiempo_agotado=True, pudo_enviarse=True), "se agotó el tiempo", True),
        (FallaDeRed(tiempo_agotado=False, pudo_enviarse=True), "pudo recibir el pedido", False),
        (FallaDeRed(tiempo_agotado=False, pudo_enviarse=False), "no se envió nada", False),
        (FallaDeRed(tiempo_agotado=False, pudo_enviarse=False, motivo="tls"), "Install Certificates", False),
    ],
)
def test_los_mensajes_de_red(falla: FallaDeRed, texto: str, tiempo_agotado: bool) -> None:
    e = error_de(cliente(Falso(falla)).certificaciones.v1.consultar, rut="1", opciones={"max_reintentos": 0})
    assert isinstance(e, ErrorDeConexion)
    assert e.operacion == "certificaciones_v1_consultar"
    assert e.tiempo_agotado is tiempo_agotado
    assert texto in str(e)
    assert str(e).startswith("certificaciones_v1_consultar: ")


def test_una_excepcion_ajena_del_transporte_da_un_texto_fijo() -> None:
    falla = RuntimeError("https://api.enrolamiento.cl/v1 Basic dTpr apikey-secreta")
    e = error_de(cliente(Falso(falla), apikey="apikey-secreta").certificaciones.v1.consultar, rut="1")
    assert isinstance(e, ErrorDeConexion)
    assert "apikey-secreta" not in str(e)
    assert "dTpr" not in str(e)
    assert "https" not in str(e)
    assert "el detalle no se muestra" in str(e)


@pytest.mark.parametrize(
    "respuesta",
    [
        None,
        Respuesta(status="200", cabeceras={}, cuerpo=b"{}"),  # type: ignore[arg-type]
        Respuesta(status=200, cabeceras={}, cuerpo="{}"),  # type: ignore[arg-type]
        Respuesta(status=200, cabeceras={"a": 1}, cuerpo=b"{}"),  # type: ignore[dict-item]
        Respuesta(status=200, cabeceras=[], cuerpo=b"{}"),  # type: ignore[arg-type]
    ],
)
def test_una_respuesta_que_no_es_respuesta(respuesta: object) -> None:
    t = Falso(cast("Respuesta", respuesta))
    e = error_de(cliente(t).certificaciones.v1.consultar, rut="1", opciones={"max_reintentos": 0})
    assert isinstance(e, ErrorDeConexion)
    assert "Respuesta" in str(e)


def test_un_2xx_que_no_es_json_no_se_repite() -> None:
    t = Falso(Respuesta(status=200, cabeceras={}, cuerpo=b"<html>"), OK)
    e = error_de(cliente(t).certificaciones.v1.consultar, rut="1")
    assert type(e) is ErrorDeApi
    assert len(t.pedidos) == 1


def test_sin_datos_es_none() -> None:
    assert cliente(Falso(Respuesta(status=204, cabeceras={}, cuerpo=b""))).certificaciones.v1.consultar(rut="1") is None


def test_un_keyboard_interrupt_del_transporte_no_se_envuelve() -> None:
    with pytest.raises(KeyboardInterrupt):
        cliente(Falso(KeyboardInterrupt())).certificaciones.v1.consultar(rut="1")


def test_los_parametros_quedan_vacios_tras_un_error() -> None:
    """El `dict` de `**params` del método generado se vacía antes de lanzar: sus valores no quedan en la traza."""
    params: dict[str, object] = {"rut": "1", "ambiente": 0}
    e = error_de(cliente().certificaciones.v1.consultar, **params)
    assert params == {"rut": "1", "ambiente": 0}  # el del llamador es otro `dict`
    assert isinstance(e, ErrorDeConfiguracion)


def test_las_piezas_internas_tampoco_se_serializan() -> None:
    c = cliente()
    ejecutor = c._ejecutor
    for objeto in (ejecutor, ejecutor.config):
        with pytest.raises(ErrorDeConfiguracion):
            pickle.dumps(objeto)
    with pytest.raises(ErrorDeConfiguracion):
        c.__reduce__()
    with pytest.raises(ErrorDeConfiguracion):
        c.__getstate__()


def test_repr_de_un_cliente_sin_configurar() -> None:
    c = ClienteEnrolamiento.__new__(ClienteEnrolamiento)
    assert repr(c) == "ClienteEnrolamiento(sin configurar)"


def test_una_opcion_que_falla_al_leerse_da_un_texto_fijo() -> None:
    class Cabeceras(dict[str, str]):
        def items(self) -> Any:  # noqa: ANN401
            raise RuntimeError("token-secreto")

    e = error_de(ClienteEnrolamiento, cabeceras=Cabeceras())
    assert str(e) == "ClienteEnrolamiento: no se pudo crear el cliente con las opciones recibidas."


def test_la_espera_por_omision_duerme_lo_pedido() -> None:
    modulo_ejecutor._dormir(0)
    modulo_ejecutor._dormir(1)
