"""El código que `tools/generate.py` escribe desde `contract/catalog.json` (guía 11).

Las mismas pruebas que `tests/GeneradorTest.php` del SDK de PHP, más las de Python: los nombres que no sirven como
argumentos con nombre, los parámetros de cabecera en snake_case, los docstrings que el catálogo no puede romper, y
los `TypedDict` bajo mypy y pyright estrictos, con una prueba de tipos negativa (un uso incorrecto que tienen que
rechazar). El generador corre siempre en una carpeta temporal: las pruebas nunca tocan lo commiteado.
"""

from __future__ import annotations

import ast
import copy
import inspect
import json
import re
import shutil
import subprocess
import sys
import textwrap
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast, get_type_hints

import pytest

from enrolamiento._generated import enums, grupos, operaciones, tipos
from enrolamiento._generated.grupos import GruposDelCliente
from enrolamiento._generated.opciones import OpcionesDeLlamada
from enrolamiento._generated.operaciones import OPERACIONES, VERSION_DEL_CONTRATO
from enrolamiento._nucleo.operacion import Operacion, Parametro

RAIZ = Path(__file__).resolve().parent.parent
GENERADOR = RAIZ / "tools" / "generate.py"
GENERADOS = RAIZ / "src" / "enrolamiento" / "_generated"
CATALOGO = RAIZ / "contract" / "catalog.json"
MINIMO = RAIZ / "tests" / "fixtures" / "catalogos" / "minimo.json"
GRUPOS_DEL_PRIMER_NIVEL = {"caf", "certificaciones", "certificados", "empresas", "portabilidad", "respaldos"}
ARCHIVOS = ["__init__.py", "enums.py", "grupos.py", "opciones.py", "operaciones.py", "tipos.py"]

Json = dict[str, Any]


# --------------------------------------------------------------------------------------------------------------------
# Ayudas
# --------------------------------------------------------------------------------------------------------------------


def valor_de_enum(nombre: str, valor: object) -> Json:
    return {"nombre": nombre, "valor": valor, "descripcion": None}


def correr(*argumentos: str) -> tuple[str, int]:
    proceso = subprocess.run(
        [sys.executable, "-X", "utf8", "-I", str(GENERADOR), *argumentos],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return proceso.stdout + proceso.stderr, proceso.returncode


def catalogo(ruta: Path = CATALOGO) -> Json:
    return cast("Json", json.loads(ruta.read_text(encoding="utf-8")))


def correr_con(catalogo_: Json, tmp_path: Path) -> tuple[str, int, Path]:
    ruta = tmp_path / "catalog.json"
    ruta.write_text(json.dumps(catalogo_, ensure_ascii=False), encoding="utf-8")
    salida = tmp_path / "salida"
    texto, codigo = correr(f"--catalogo={ruta}", f"--salida={salida}")
    return texto, codigo, salida


def archivos_py(carpeta: Path) -> list[str]:
    if not carpeta.is_dir():
        return []
    return sorted(p.relative_to(carpeta).as_posix() for p in carpeta.rglob("*.py") if "__pycache__" not in p.parts)


def operacion(catalogo_: Json, id_: str) -> Json:
    return next(cast("Json", op) for op in catalogo_["operaciones"] if op["id"] == id_)


def con_operacion(cambio: Mapping[str, object]) -> Json:
    """El catálogo real con una operación más: una copia de `certificaciones_v1_stats` con el cambio."""
    resultado = catalogo()
    nueva = copy.deepcopy(operacion(resultado, "certificaciones_v1_stats"))
    nueva.update({"id": "nueva_v1_operacion", **cambio})
    resultado["operaciones"].append(nueva)
    return resultado


def paquete_temporal(salida: Path, tmp_path: Path) -> Path:
    """Un paquete `enrolamiento` con el `_nucleo` del repositorio y lo generado en `salida`, para importarlo o
    revisarlo con mypy y pyright sin tocar el paquete instalado."""
    raiz = tmp_path / "paquete"
    paquete = raiz / "enrolamiento"
    paquete.mkdir(parents=True)
    (paquete / "__init__.py").write_text("", encoding="utf-8")
    (paquete / "py.typed").write_text("", encoding="utf-8")
    shutil.copytree(RAIZ / "src" / "enrolamiento" / "_nucleo", paquete / "_nucleo")
    shutil.copytree(salida, paquete / "_generated")
    return raiz


def grupo_por_ruta(cliente: object, ruta: list[str]) -> object:
    actual = cliente
    for parte in ruta:
        actual = getattr(actual, parte)
    return actual


def serpiente(nombre: str) -> str:
    partes = [p for trozo in re.split(r"[._]", nombre) for p in re.split(r"(?<=[a-z0-9])(?=[A-Z])", trozo)]
    return "_".join(p.lower() for p in partes)


class EjecutorFalso:
    def __init__(self) -> None:
        self.llamadas: list[tuple[Operacion, dict[str, object], OpcionesDeLlamada | None]] = []

    def ejecutar(
        self,
        operacion: Operacion,
        params: Mapping[str, object],
        opciones: OpcionesDeLlamada | None,
        /,
    ) -> object:
        self.llamadas.append((operacion, dict(params), opciones))
        return {"respuesta": operacion.id}


class ClienteFalso(GruposDelCliente):
    def __init__(self, ejecutor: EjecutorFalso) -> None:
        GruposDelCliente.__init__(self, ejecutor)


# --------------------------------------------------------------------------------------------------------------------
# Lo commiteado
# --------------------------------------------------------------------------------------------------------------------


def test_regenerar_no_da_diferencias() -> None:
    salida, codigo = correr("--check")

    assert codigo == 0, salida


def test_generar_en_otra_carpeta_da_los_mismos_bytes_que_lo_commiteado(tmp_path: Path) -> None:
    salida, codigo = correr(f"--salida={tmp_path}")

    assert codigo == 0, salida
    assert archivos_py(tmp_path) == ARCHIVOS == archivos_py(GENERADOS)
    for archivo in ARCHIVOS:
        assert (tmp_path / archivo).read_bytes() == (GENERADOS / archivo).read_bytes(), archivo


def test_la_salida_no_depende_del_orden_del_catalogo(tmp_path: Path) -> None:
    desordenado = catalogo()
    desordenado["operaciones"].reverse()
    desordenado["enums"].reverse()
    desordenado["esquemas"] = dict(reversed(list(desordenado["esquemas"].items())))
    for op in desordenado["operaciones"]:
        op["parametros"] = dict(reversed(list(op["parametros"].items())))

    salida, codigo, carpeta = correr_con(desordenado, tmp_path)

    assert codigo == 0, salida
    for archivo in ARCHIVOS:
        assert (carpeta / archivo).read_bytes() == (GENERADOS / archivo).read_bytes(), archivo


def test_lo_generado_lleva_el_encabezado_de_no_editar_y_es_utf8_con_lf() -> None:
    for archivo in ARCHIVOS:
        crudo = (GENERADOS / archivo).read_bytes()
        assert crudo.startswith(b"# Generado por tools/generate.py desde contract/catalog.json. No editar.\n"), archivo
        assert b"\r" not in crudo, archivo
        assert crudo.endswith(b"\n"), archivo
        crudo.decode("utf-8")


def test_el_check_falla_si_lo_generado_difiere(tmp_path: Path) -> None:
    shutil.copytree(GENERADOS, tmp_path, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    with (tmp_path / "enums.py").open("a", encoding="utf-8") as archivo:
        archivo.write("# cambio a mano\n")

    salida, codigo = correr("--check", f"--salida={tmp_path}")

    assert codigo == 1, salida
    assert f"{tmp_path}/enums.py" in salida
    assert "operaciones.py" not in salida


def test_el_check_falla_con_un_archivo_que_el_generador_no_escribe(tmp_path: Path) -> None:
    shutil.copytree(GENERADOS, tmp_path, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    (tmp_path / "sobrante.py").write_text("", encoding="utf-8")

    salida, codigo = correr("--check", f"--salida={tmp_path}")

    assert codigo == 1, salida
    assert f"{tmp_path}/sobrante.py" in salida
    assert (tmp_path / "sobrante.py").exists()


def test_generar_arregla_lo_que_difiere_y_borra_lo_que_sobra(tmp_path: Path) -> None:
    shutil.copytree(GENERADOS, tmp_path, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__"))
    with (tmp_path / "tipos.py").open("a", encoding="utf-8") as archivo:
        archivo.write("# cambio a mano\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "sobrante.py").write_text("", encoding="utf-8")

    salida, codigo = correr(f"--salida={tmp_path}")

    assert codigo == 0, salida
    assert (tmp_path / "tipos.py").read_bytes() == (GENERADOS / "tipos.py").read_bytes()
    assert not (tmp_path / "sub" / "sobrante.py").exists()
    assert correr("--check", f"--salida={tmp_path}")[1] == 0


@pytest.mark.parametrize("argumentos", [["--salida"], ["--salida="], ["--otra"], ["check"], ["--catalogo="]])
def test_un_argumento_que_no_sirve_sale_con_dos(argumentos: list[str]) -> None:
    salida, codigo = correr(*argumentos)

    assert codigo == 2, salida
    assert "Uso:" in salida


# --------------------------------------------------------------------------------------------------------------------
# Las operaciones
# --------------------------------------------------------------------------------------------------------------------


def test_la_version_del_contrato_es_la_del_catalogo() -> None:
    assert VERSION_DEL_CONTRATO == "1.20.0" == catalogo()["versionDelContrato"]


def test_hay_una_operacion_por_cada_una_del_catalogo() -> None:
    ids = [op["id"] for op in catalogo()["operaciones"]]

    assert len(OPERACIONES) == 34
    assert list(OPERACIONES) == ids
    for id_, op in OPERACIONES.items():
        assert isinstance(op, Operacion)
        assert op.id == id_


def test_las_operaciones_son_de_solo_lectura() -> None:
    with pytest.raises(TypeError):
        cast("dict[str, Operacion]", OPERACIONES)["otra"] = OPERACIONES["caf_v1_descargar"]


def test_cada_operacion_es_igual_a_la_del_catalogo() -> None:
    campos = {
        "grupo": "grupo",
        "nombre": "nombre",
        "metodo": "metodo",
        "ruta": "ruta",
        "en_ruta": "enRuta",
        "en_query": "enQuery",
        "en_cuerpo": "enCuerpo",
        "cuerpo": "cuerpo",
        "idempotente": "idempotente",
        "irreversible": "irreversible",
        "ambiente": "ambiente",
        "ambiente_obligatorio": "ambienteObligatorio",
        "query_fija": "queryFija",
    }
    for esperada in catalogo()["operaciones"]:
        op = OPERACIONES[esperada["id"]]
        for campo, clave in campos.items():
            valor: object = getattr(op, campo)
            if isinstance(valor, tuple):
                valor = list(cast("tuple[object, ...]", valor))
            assert valor == esperada[clave], f"{op.id}.{campo}"
        for lista in ("automatico", "manual", "nunca"):
            assert list(getattr(op.reintentable, lista)) == esperada["reintentable"][lista], op.id
        # Los parámetros: los mismos, salvo los de cabecera, que van por su nombre en Python.
        renombre = {
            clave: cabecera.removeprefix("X-").replace("-", "_").lower()
            for clave, cabecera in esperada["enCabecera"].items()
        }
        assert op.en_cabecera == {renombre[k]: v for k, v in esperada["enCabecera"].items()}, op.id
        esperados = {renombre.get(k, k): v for k, v in esperada["parametros"].items()}
        assert set(op.parametros) == set(esperados), op.id
        for nombre, parametro in op.parametros.items():
            assert parametro == Parametro(requerido=esperados[nombre]["requerido"], tipo=esperados[nombre]["tipo"])


def test_caf_descargar() -> None:
    op = OPERACIONES["caf_v1_descargar"]

    assert op.metodo == "POST"
    assert op.ruta == "/v1/caf/{rut}/descargar/{tipoDocumento}/{cantidad}"
    assert op.en_ruta == ("rut", "tipoDocumento", "cantidad")
    assert op.ambiente == "query"
    assert op.ambiente_obligatorio
    assert not op.idempotente
    assert op.reintentable.automatico == ("409", "429")
    assert op.grupo == ("caf",)
    assert op.nombre == "descargar"
    assert op.cuerpo == "plano"
    assert op.en_cuerpo == ("Contrasenna", "Data")


def test_el_ambiente_en_la_ruta_y_la_query_fija() -> None:
    assert OPERACIONES["empresas_v1_permisos"].ambiente == "ruta"
    assert OPERACIONES["respaldos_v1_descargar"].query_fija == {"formato": "json"}
    assert OPERACIONES["caf_v1_descargar"].query_fija == {}


def test_los_parametros_de_cabecera_van_por_la_cabecera_en_snake_case() -> None:
    """Guía 1: `X-Consultar-Sii` → `consultar_sii`, no el `consultarSii` del catálogo (el nombre de Node)."""
    for id_ in ("caf_v1_descargar", "caf_v1_anulacion_masiva_anular"):
        op = OPERACIONES[id_]
        assert op.en_cabecera == {"consultar_sii": "X-Consultar-Sii"}
        assert "consultar_sii" in op.parametros
        assert "consultarSii" not in op.parametros
    claves = tipos.CafDescargarParams.__optional_keys__ | tipos.CafDescargarParams.__required_keys__
    assert "consultar_sii" in claves
    assert "consultarSii" not in claves
    # Los de ruta, query y cuerpo conservan el nombre del contrato.
    assert {"tipoDocumento", "descargarCafAntiguos", "Contrasenna"} <= claves


# --------------------------------------------------------------------------------------------------------------------
# Los grupos y los métodos
# --------------------------------------------------------------------------------------------------------------------


def test_un_metodo_por_operacion_que_llama_al_ejecutor_con_su_operacion() -> None:
    ejecutor = EjecutorFalso()
    cliente = ClienteFalso(ejecutor)
    opciones: OpcionesDeLlamada = {"timeout_ms": 1000}

    vistos = 0
    for esperada in catalogo()["operaciones"]:
        grupo = grupo_por_ruta(cliente, [serpiente(g) for g in esperada["grupo"]])
        metodo = getattr(grupo, serpiente(esperada["nombre"]))
        respuesta = metodo(opciones=opciones, rut="76123456-7")
        operacion_, params, opciones_ = ejecutor.llamadas[-1]
        assert operacion_ is OPERACIONES[esperada["id"]]
        assert params == {"rut": "76123456-7"}
        assert opciones_ is opciones
        assert respuesta == {"respuesta": esperada["id"]}
        vistos += 1
    assert vistos == len(ejecutor.llamadas) == 34


def test_los_nombres_de_los_metodos() -> None:
    cliente = ClienteFalso(EjecutorFalso())

    assert callable(cliente.caf.descargar)
    assert callable(cliente.caf.anulacion_masiva_anular)
    assert callable(cliente.caf.detalle_folios_todos)
    assert callable(cliente.caf.olvidar_memoria)
    assert callable(cliente.certificaciones.v1.stats)
    assert callable(cliente.certificaciones.v2.crear)
    assert callable(cliente.certificados.descargar_e_cert)
    assert callable(cliente.respaldos.descargar)


def test_la_firma_de_cada_metodo_es_solo_por_nombre() -> None:
    for clase in (grupos.Caf, grupos.CertificacionesV1, grupos.CertificacionesV2, grupos.Respaldos):
        for nombre, funcion in inspect.getmembers(clase, inspect.isfunction):
            if nombre.startswith("_"):
                continue
            parametros = list(inspect.signature(funcion).parameters.values())
            assert [p.name for p in parametros] == ["self", "opciones", "params"], nombre
            assert parametros[1].kind is inspect.Parameter.KEYWORD_ONLY
            assert parametros[1].default is None
            assert parametros[2].kind is inspect.Parameter.VAR_KEYWORD


def test_los_grupos_son_de_solo_lectura_y_se_crean_una_vez() -> None:
    cliente = ClienteFalso(EjecutorFalso())

    assert cliente.caf is cliente.caf
    assert cliente.certificaciones.v1 is cliente.certificaciones.v1
    with pytest.raises(AttributeError):
        cliente.caf = cliente.caf  # type: ignore[misc]
    with pytest.raises(TypeError):
        vars(cliente.caf)


def test_los_grupos_del_cliente_son_los_del_catalogo() -> None:
    primer_nivel = {g[0] for g in (op["grupo"] for op in catalogo()["operaciones"])}
    propiedades = {n for n, v in vars(GruposDelCliente).items() if isinstance(v, property)}

    assert propiedades == primer_nivel == GRUPOS_DEL_PRIMER_NIVEL


def test_el_docstring_de_un_metodo_sale_del_resumen_y_los_parametros() -> None:
    doc = inspect.getdoc(grupos.Caf.descargar)

    assert doc is not None
    assert doc.startswith("Descargar un CAF desde el SII.")
    assert "Operación `caf_v1_descargar` del contrato." in doc
    assert "rut (requerido): RUT de la empresa." in doc
    assert "consultar_sii: Con `forzar`" in doc
    assert "**Irreversible.**" in (inspect.getdoc(grupos.Caf.anulacion_masiva_anular) or "")
    assert "**Irreversible.**" not in doc


# --------------------------------------------------------------------------------------------------------------------
# Los tipos
# --------------------------------------------------------------------------------------------------------------------


def test_las_entradas_son_cerradas_con_sus_requeridos() -> None:
    assert tipos.CafDescargarParams.__total__
    assert tipos.CafDescargarParams.__required_keys__ == {"rut", "tipoDocumento", "cantidad"}
    assert "ambiente" in tipos.CafDescargarParams.__optional_keys__
    # Una operación sin ambiente no lo ofrece, aunque el catálogo lo nombre.
    memoria = tipos.CafOlvidarMemoriaParams
    assert "ambiente" not in memoria.__optional_keys__ | memoria.__required_keys__
    assert tipos.CertificacionesV1StatsParams.__required_keys__ == frozenset()


def test_las_salidas_son_abiertas() -> None:
    for nombre in catalogo()["esquemas"]:
        forma = getattr(tipos, nombre)
        assert not forma.__total__, nombre
        assert forma.__required_keys__ == frozenset(), nombre


def test_los_tipos_se_resuelven_en_tiempo_de_ejecucion() -> None:
    """Las referencias entre comillas (un esquema que se nombra a sí mismo o a otro de más abajo) se resuelven."""
    for valor in vars(tipos).values():
        if isinstance(valor, type) and valor.__module__ == tipos.__name__:
            get_type_hints(valor)
    for clase in vars(grupos).values():
        if isinstance(clase, type) and clase.__module__ == grupos.__name__:
            for nombre, funcion in inspect.getmembers(clase, inspect.isfunction):
                if not nombre.startswith("_"):
                    get_type_hints(funcion, dict(vars(grupos)))


def test_los_enums_son_int_comunes() -> None:
    assert enums.Ambiente.HOMOLOGACION == 0
    assert type(enums.Ambiente.HOMOLOGACION) is int
    assert enums.EstadoCertificacion.EN_PROGRESO == 1
    assert enums.EtapaCertificacion.VERIFICACION_SII == 0
    for nombre, clase in vars(enums).items():
        if isinstance(clase, type) and clase.__module__ == enums.__name__:
            constantes = {k: v for k, v in vars(clase).items() if k.isupper()}
            assert constantes, nombre
            assert all(type(v) is int for v in constantes.values()), nombre


def test_la_version_esta_en_operaciones() -> None:
    assert operaciones.VERSION_DEL_CONTRATO == VERSION_DEL_CONTRATO


# --------------------------------------------------------------------------------------------------------------------
# El catálogo de prueba
# --------------------------------------------------------------------------------------------------------------------


def test_el_catalogo_minimo_genera_un_paquete_que_funciona(tmp_path: Path) -> None:
    salida, codigo, carpeta = correr_con(catalogo(MINIMO), tmp_path)
    assert codigo == 0, salida
    raiz = paquete_temporal(carpeta, tmp_path)
    programa = textwrap.dedent(
        """
        import sys
        sys.path.insert(0, sys.argv[1])
        import enrolamiento
        assert enrolamiento.__file__.startswith(sys.argv[1])
        from enrolamiento._generated import enums, grupos, operaciones, tipos

        class Ejecutor:
            def ejecutar(self, operacion, params, opciones, /):
                return (operacion.id, dict(params), opciones)

        class Cliente(grupos.GruposDelCliente):
            def __init__(self):
                grupos.GruposDelCliente.__init__(self, Ejecutor())

        cliente = Cliente()
        assert cliente.dos.v1.contar() == ("dos_v1_contar", {}, None)
        leido = cliente.uno.leer(rut="1", consultar_sii="forzar")
        assert leido == ("uno_v1_leer", {"rut": "1", "consultar_sii": "forzar"}, None)
        assert cliente.uno.lote_borrar(Ids=[1]) is None
        op = operaciones.OPERACIONES["uno_v1_leer"]
        assert op.en_cabecera == {"consultar_sii": "X-Consultar-Sii"}
        assert sorted(op.parametros) == ["ambiente", "color", "consultar_sii", "rut"]
        assert operaciones.OPERACIONES["dos_v1_raro"].query_fija == {"formato": "json"}
        assert operaciones.VERSION_DEL_CONTRATO == "1.0.0"
        assert enums.Color.ROJO_OSCURO == "rojo_oscuro" and type(enums.Color.AZUL) is str
        assert tipos.Raro.__optional_keys__ == {"class", "con-guion", "normal"}
        assert tipos.UnoLeerParams.__required_keys__ == {"rut"}
        assert tipos.UnoLoteBorrarParams.__required_keys__ == {"Ids"}
        assert tipos.UnoLoteBorrarParamsDatos.__total__ is False
        import typing
        typing.get_type_hints(tipos.Nodo)
        print("bien")
        """
    )
    proceso = subprocess.run(
        [sys.executable, "-X", "utf8", "-I", "-c", programa, str(raiz)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert proceso.stdout.strip() == "bien", proceso.stdout + proceso.stderr


def test_el_catalogo_minimo_genera_lo_esperado(tmp_path: Path) -> None:
    salida, codigo, carpeta = correr_con(catalogo(MINIMO), tmp_path)
    assert codigo == 0, salida

    texto = (carpeta / "tipos.py").read_text(encoding="utf-8")
    assert 'hijos: "list[Nodo]"' in texto
    assert 'padre: "Nodo | None"' in texto
    assert "peso: float | None" in texto
    assert "extra: object" in texto
    assert "porColor: dict[str, int]" in texto
    assert "color: NotRequired[str]" in texto
    assert "ambiente: NotRequired[Literal[0, 1]]" in texto
    assert 'Raro = TypedDict(\n    "Raro",\n' in texto
    grupos_ = (carpeta / "grupos.py").read_text(encoding="utf-8")
    assert "def lote_borrar(" in grupos_
    assert ") -> Nodo | None:" in grupos_
    assert ") -> None:\n" in grupos_
    assert '"""La operación `dos_v1_raro`.' in grupos_


@pytest.mark.parametrize(
    ("version", "aceptada"),
    [
        ("1.19.0 */ x", False),
        ("1.19.0\n", False),
        ('1.19.0"', False),
        ("1.19", False),
        ("v1.19.0", False),
        ("", False),
        (3, False),
        ("2.0.0-rc.1", True),
    ],
)
def test_la_version_del_contrato_tiene_que_ser_semver(version: object, aceptada: bool, tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    minimo["versionDelContrato"] = version

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    if aceptada:
        assert codigo == 0, salida
        assert f'VERSION_DEL_CONTRATO: Final = "{version}"' in (carpeta / "operaciones.py").read_text(encoding="utf-8")
    else:
        assert codigo == 2, salida
        assert "versionDelContrato" in salida
        assert archivos_py(carpeta) == []


@pytest.mark.parametrize("formato", [2, 0, "1", True, 1.0, None, "falta"])
def test_un_formato_inesperado_sale_con_dos(formato: object, tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    if formato == "falta":
        del minimo["formato"]
    else:
        minimo["formato"] = formato

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    assert codigo == 2, salida
    assert "formato 1" in salida
    assert archivos_py(carpeta) == []


def test_un_catalogo_que_no_es_json_sale_con_dos(tmp_path: Path) -> None:
    for texto in ("{", '{"formato": NaN}', "[]"):
        ruta = tmp_path / "catalog.json"
        ruta.write_text(texto, encoding="utf-8")
        salida, codigo = correr(f"--catalogo={ruta}", f"--salida={tmp_path / 'salida'}")
        assert codigo == 2, salida
    salida, codigo = correr(f"--catalogo={tmp_path / 'no-existe.json'}", f"--salida={tmp_path / 'salida'}")
    assert codigo == 2, salida
    assert archivos_py(tmp_path / "salida") == []


@pytest.mark.parametrize(
    ("tipo", "mencion"),
    [
        ({"t": "fecha"}, '"fecha"'),
        ({"t": "ref", "nombre": "NoEsta"}, '"NoEsta"'),
        ({"t": "enum", "nombre": "NoEsta"}, '"NoEsta"'),
        ({"t": "lista"}, "un tipo que no es un objeto"),
        ({"t": "objeto"}, "no es un mapa"),
        ("texto", "«tipo»"),
    ],
)
def test_un_tipo_desconocido_sale_con_dos(tipo: object, mencion: str, tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    operacion(minimo, "uno_v1_leer")["parametros"]["rut"]["tipo"] = tipo

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    assert codigo == 2, salida
    assert mencion in salida
    assert archivos_py(carpeta) == []


@pytest.mark.parametrize(
    "cambio",
    [
        {"metodo": "PATCH"},
        {"cuerpo": "json"},
        {"ambiente": "cabecera"},
        {"idempotente": "desconocido"},
        {"grupo": "uno"},
        {"enCabecera": {"a": 1}},
        {"reintentable": {"automatico": []}},
        {"resumen": None},
        {"respuesta": "texto"},
        {"parametros": []},
    ],
)
def test_una_operacion_con_un_campo_que_no_sirve_sale_con_dos(cambio: Json, tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    operacion(minimo, "dos_v1_contar").update(cambio)

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    assert codigo == 2, salida
    assert "dos_v1_contar" in salida
    assert next(iter(cambio)) in salida
    assert archivos_py(carpeta) == []


def test_una_operacion_repetida_sale_con_dos(tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    minimo["operaciones"].append(copy.deepcopy(operacion(minimo, "dos_v1_contar")))

    salida, codigo, _ = correr_con(minimo, tmp_path)

    assert codigo == 2, salida
    assert "dos_v1_contar: está repetida" in salida


# --------------------------------------------------------------------------------------------------------------------
# Los enums
# --------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("nombre", "clase"), [("None", "NoneEnum"), ("Final", "FinalEnum"), ("match", "matchEnum")])
def test_un_enum_con_nombre_reservado_lleva_el_sufijo_enum(nombre: str, clase: str, tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    minimo["enums"].append(
        {"nombre": nombre, "descripcion": None, "tipo": "entero", "valores": [valor_de_enum("Uno", 1)]}
    )

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    assert codigo == 0, salida
    texto = (carpeta / "enums.py").read_text(encoding="utf-8")
    assert f"class {clase}:" in texto
    assert "    UNO: Final = 1\n" in texto


@pytest.mark.parametrize(
    ("enum", "mencion"),
    [
        ({"nombre": "Mal-Nombre", "descripcion": None, "valores": [valor_de_enum("Uno", 1)]}, "Mal-Nombre"),
        ({"nombre": "Texto", "descripcion": None, "valores": [valor_de_enum("Uno", "uno")]}, "Texto.Uno"),
        (
            {"nombre": "Num", "descripcion": None, "tipo": "texto", "valores": [valor_de_enum("Uno", 1)]},
            "Num.Uno",
        ),
        (
            {
                "nombre": "Doble",
                "descripcion": None,
                "valores": [
                    {"nombre": "EnProgreso", "valor": 1, "descripcion": None},
                    {"nombre": "En_Progreso", "valor": 2, "descripcion": None},
                ],
            },
            "EN_PROGRESO",
        ),
        ({"nombre": "Desc", "descripcion": 3, "valores": [{"nombre": "Uno", "valor": 1, "descripcion": None}]}, "Desc"),
        ({"nombre": "ambiente", "descripcion": None, "valores": [valor_de_enum("Uno", 1)]}, "ambiente"),
        ({"nombre": "Vacio", "descripcion": None, "valores": []}, "Vacio"),
        ({"nombre": "Bool", "descripcion": None, "valores": [valor_de_enum("Si", True)]}, "Bool.Si"),
        ({"nombre": "Tipo", "descripcion": None, "tipo": "numero", "valores": []}, "Tipo"),
    ],
)
def test_un_enum_invalido_sale_con_dos(enum: Json, mencion: str, tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    minimo["enums"].append(enum)

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    assert codigo == 2, salida
    assert mencion in salida
    assert archivos_py(carpeta) == []


# --------------------------------------------------------------------------------------------------------------------
# Los textos del catálogo no rompen ni inyectan
# --------------------------------------------------------------------------------------------------------------------

PELIGROSO = 'Uno """ exit(9) """ \\N{BULLET} \\ fin\x00\x1b[31m\u202e\u2028 "\r\nDos \'\'\' ""'
PELIGROSO_SANEADO = 'Uno """ exit(9) """ \\N{BULLET} \\ fin[31m "\nDos \'\'\' ""'


def test_las_descripciones_no_cierran_el_docstring_ni_inyectan_codigo(tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    leer = operacion(minimo, "uno_v1_leer")
    leer["resumen"] = PELIGROSO
    leer["parametros"]["rut"]["descripcion"] = PELIGROSO
    minimo["enums"][0]["descripcion"] = PELIGROSO
    minimo["enums"][0]["valores"][0]["descripcion"] = PELIGROSO
    minimo["esquemas"]["Nodo"]["descripcion"] = PELIGROSO
    minimo["esquemas"]["Nodo"]["propiedades"]["hijos"]["descripcion"] = PELIGROSO

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    assert codigo == 0, salida
    for archivo in ARCHIVOS:
        texto = (carpeta / archivo).read_text(encoding="utf-8")
        assert "\u202e" not in texto
        assert "\x00" not in texto
        assert "\x1b" not in texto
        assert "\u2028" not in texto
        assert "\r" not in texto
        arbol = ast.parse(texto)
        # Ninguna llamada a exit ni ningún nombre que no puso el generador.
        assert "exit" not in {n.id for n in ast.walk(arbol) if isinstance(n, ast.Name)}, archivo
    arbol = ast.parse((carpeta / "grupos.py").read_text(encoding="utf-8"))
    leer_ = next(n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == "leer")
    assert [type(s) for s in leer_.body] == [ast.Expr, ast.Assign, ast.Assign, ast.Return]
    doc = ast.get_docstring(leer_, clean=False) or ""
    assert doc.startswith(PELIGROSO_SANEADO.split("\n", maxsplit=1)[0])
    assert "        Dos ''' \"\"" in doc
    arbol_de_enums = ast.parse((carpeta / "enums.py").read_text(encoding="utf-8"))
    clase = next(n for n in ast.walk(arbol_de_enums) if isinstance(n, ast.ClassDef))
    assert (ast.get_docstring(clase) or "").startswith(PELIGROSO_SANEADO)


def test_las_descripciones_largas_se_parten_en_el_ancho(tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    operacion(minimo, "uno_v1_leer")["parametros"]["rut"]["descripcion"] = " ".join(["palabra"] * 60)

    salida, codigo, carpeta = correr_con(minimo, tmp_path)

    assert codigo == 0, salida
    for archivo in ARCHIVOS:
        for linea in (carpeta / archivo).read_text(encoding="utf-8").split("\n"):
            assert len(linea) <= 120, linea


# --------------------------------------------------------------------------------------------------------------------
# Los nombres que no sirven en Python
# --------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("cambio", "mencion"),
    [
        ({"grupo": ["caf"], "nombre": "class"}, "`class`"),
        ({"grupo": ["caf"], "nombre": "match"}, "`match`"),
        ({"grupo": ["caf"], "nombre": "lambda"}, "`lambda`"),
        ({"grupo": ["caf"], "nombre": "descargar"}, "`descargar`"),
        ({"grupo": ["caf"], "nombre": "anulacion.masiva_anular"}, "`anulacion_masiva_anular`"),
        ({"grupo": ["caf"], "nombre": "detalleFolios"}, "`detalle_folios`"),
        ({"grupo": ["caf"], "nombre": "ejecutor"}, "`ejecutor`"),
        ({"grupo": ["caf"], "nombre": "uno-dos"}, "uno-dos"),
        ({"grupo": ["caf"], "nombre": "_privado"}, "_privado"),
        ({"grupo": ["caf"], "nombre": "ñandú"}, "ñandú"),
        ({"grupo": ["class"], "nombre": "uno"}, "`class`"),
        ({"grupo": ["type"], "nombre": "uno"}, "`type`"),
        ({"grupo": ["transporte"], "nombre": "uno"}, "`transporte`"),
        ({"grupo": ["urlBase"], "nombre": "uno"}, "`url_base`"),
        ({"grupo": ["VERSION"], "nombre": "uno"}, "`version`"),
        ({"grupo": ["webhooks"], "nombre": "uno"}, "`webhooks`"),
        ({"grupo": ["caf", "descargar"], "nombre": "uno"}, "`descargar`"),
        ({"grupo": ["caf", "ejecutor"], "nombre": "uno"}, "`ejecutor`"),
        ({"grupo": ["caf-v2"], "nombre": "uno"}, "caf-v2"),
        ({"grupo": [], "nombre": "uno"}, "vacío"),
        ({"grupo": ["certificaciones_v1"], "nombre": "uno"}, "`CertificacionesV1`"),
        ({"grupo": ["grupos_del_cliente"], "nombre": "uno"}, "`GruposDelCliente`"),
        ({"grupo": ["typed_dict"], "nombre": "uno"}, "`TypedDict`"),
        ({"grupo": ["certificacion"], "nombre": "uno"}, "`Certificacion`"),
        ({"grupo": ["set"], "nombre": "uno"}, "`Set`"),
    ],
)
def test_un_nombre_que_choca_sale_con_dos_y_lo_nombra(cambio: Json, mencion: str, tmp_path: Path) -> None:
    salida, codigo, carpeta = correr_con(con_operacion(cambio), tmp_path)

    assert codigo == 2, salida
    assert mencion in salida
    assert archivos_py(carpeta) == []


@pytest.mark.parametrize(
    ("nombre", "mencion"),
    [
        ("1x", "«1x» no es un identificador"),
        ("a-b", "«a-b» no es un identificador"),
        ("ñandú", "«ñandú» no es un identificador"),
        ("__x", "«__x» no es un identificador"),
        ("class", "`class` es una palabra reservada"),
        ("None", "`None` es una palabra reservada"),
        ("match", "`match` es una palabra reservada"),
        ("type", "`type` es una palabra reservada"),
        ("opciones", "`opciones` choca"),
        ("self", "`self` choca"),
    ],
)
def test_un_parametro_que_no_sirve_como_argumento_con_nombre_sale_con_dos(
    nombre: str, mencion: str, tmp_path: Path
) -> None:
    parametro = {"tipo": {"t": "texto"}, "requerido": False, "descripcion": None}

    cambio = {"grupo": ["otros"], "parametros": {nombre: parametro}}

    salida, codigo, carpeta = correr_con(con_operacion(cambio), tmp_path)

    assert codigo == 2, salida
    assert mencion in salida
    assert archivos_py(carpeta) == []


@pytest.mark.parametrize(
    ("cabecera", "nombre"),
    [
        ("X-Otra-Cosa", "otra_cosa"),
        ("X-Respuesta-De-Memoria", "respuesta_de_memoria"),
        ("Idempotency-Key", "idempotency_key"),
    ],
)
def test_un_parametro_de_cabecera_se_llama_como_la_cabecera(cabecera: str, nombre: str, tmp_path: Path) -> None:
    parametro = {"tipo": {"t": "texto"}, "requerido": True, "descripcion": "Una cabecera."}
    cambio = {"grupo": ["otros"], "parametros": {"otraCosa": parametro}, "enCabecera": {"otraCosa": cabecera}}

    salida, codigo, carpeta = correr_con(con_operacion(cambio), tmp_path)

    assert codigo == 0, salida
    texto = (carpeta / "operaciones.py").read_text(encoding="utf-8")
    assert f'en_cabecera={{"{nombre}": "{cabecera}"}},' in texto
    assert f'"{nombre}": Parametro(requerido=True, tipo={{"t": "texto"}})' in texto
    assert f"    {nombre}: str\n" in (carpeta / "tipos.py").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("parametros", "en_cabecera", "mencion"),
    [
        ({"consultarSii": {}, "consultar_sii": {}}, {"consultarSii": "X-Consultar-Sii"}, "`consultar_sii`"),
        ({"clase": {}}, {"clase": "X-Class"}, "`class`"),
        ({"opc": {}}, {"opc": "X-Opciones"}, "`opciones`"),
        ({"mal": {}}, {"mal": "X_Mal"}, "X_Mal"),
        ({"mal": {}}, {"mal": "X-Ñandú"}, "X-Ñandú"),
        ({}, {"falta": "X-Falta"}, "«falta»"),
    ],
)
def test_un_parametro_de_cabecera_que_no_sirve_sale_con_dos(
    parametros: Json, en_cabecera: Json, mencion: str, tmp_path: Path
) -> None:
    parametro = {"tipo": {"t": "texto"}, "requerido": False, "descripcion": None}
    cambio = {"grupo": ["otros"], "parametros": dict.fromkeys(parametros, parametro), "enCabecera": en_cabecera}

    salida, codigo, carpeta = correr_con(con_operacion(cambio), tmp_path)

    assert codigo == 2, salida
    assert mencion in salida
    assert archivos_py(carpeta) == []


def test_un_esquema_que_choca_con_un_parametro_sale_con_dos(tmp_path: Path) -> None:
    minimo = catalogo(MINIMO)
    minimo["esquemas"]["UnoLeerParams"] = {"descripcion": None, "propiedades": {}}

    salida, codigo, _ = correr_con(minimo, tmp_path)

    assert codigo == 2, salida
    assert "`UnoLeerParams`" in salida


def test_el_generador_conoce_los_miembros_del_cliente() -> None:
    """Los miembros públicos de `GruposDelCliente` son solo los grupos. Cuando exista `ClienteEnrolamiento`, sus
    miembros públicos que no son grupos tienen que estar en `MIEMBROS_DEL_CLIENTE` del generador."""
    fuente = GENERADOR.read_text(encoding="utf-8")
    bloque = re.search(r"MIEMBROS_DEL_CLIENTE = \((.*?)\)\n", fuente, re.DOTALL)
    assert bloque is not None
    conocidos = {n.lower() for n in re.findall(r'"([^"]+)"', bloque.group(1))}
    publicos = {n for n in dir(GruposDelCliente) if not n.startswith("_")}
    assert publicos == GRUPOS_DEL_PRIMER_NIVEL
    assert not publicos & conocidos
    try:
        import enrolamiento

        cliente = cast("type | None", getattr(enrolamiento, "ClienteEnrolamiento", None))
    except ImportError:  # pragma: no cover
        cliente = None
    if cliente is not None:  # pragma: no cover - lo activa la integración
        propios = {n for n in dir(cliente) if not n.startswith("_")} - publicos
        assert {n.lower() for n in propios} <= conocidos, propios - conocidos


# --------------------------------------------------------------------------------------------------------------------
# mypy y pyright estrictos sobre lo generado, con un uso correcto y uno incorrecto
# --------------------------------------------------------------------------------------------------------------------

PREAMBULO = """\
from collections.abc import Mapping

from enrolamiento._generated.grupos import GruposDelCliente
from enrolamiento._generated.opciones import OpcionesDeLlamada
from enrolamiento._nucleo.operacion import Operacion


class Ejecutor:
    def ejecutar(
        self, operacion: Operacion, params: Mapping[str, object], opciones: OpcionesDeLlamada | None, /
    ) -> object:
        return None


class Cliente(GruposDelCliente):
    def __init__(self) -> None:
        GruposDelCliente.__init__(self, Ejecutor())


cliente = Cliente()
"""

USO_CORRECTO = (
    PREAMBULO
    + """
from enrolamiento._generated.enums import Ambiente

caf: str | None = cliente.caf.descargar(
    rut="76123456-7",
    tipoDocumento=33,
    cantidad=10,
    ambiente=Ambiente.HOMOLOGACION,
    consultar_sii="forzar",
    opciones={"timeout_ms": 1000, "max_reintentos": 0, "cabeceras": {"User-Agent": "mi-erp/2.3"}},
)
anuladas = cliente.caf.anulacion_masiva_anular(rut="1", tipoDocumento=33, folioInicial=1, folioFinal=2, ambiente=0)
anulados: int | None = anuladas.get("Anulados") if anuladas is not None else None
stats = cliente.certificaciones.v1.stats()
total: int | None = stats.get("Total") if stats is not None else None
lista = cliente.certificaciones.v1.buscar(pagina=1, cantidadPorPagina=10)
primera: str | None = lista[0].get("RUT") if lista else None
memoria: int | None = cliente.caf.olvidar_memoria(rut="1")
respaldo = cliente.respaldos.consultar(id="abc")
documentos = respaldo.get("documentos", {}).get("emitidos") if respaldo is not None else None
"""
)

# Cada línea marcada con `# mal` tiene que dar al menos un error en mypy y en pyright; las demás, ninguno.
USO_INCORRECTO = (
    PREAMBULO
    + """
cliente.caf.descargar(rut="1", tipoDocumento=33)  # mal: falta cantidad
cliente.caf.descargar(rut="1", tipoDocumento=33, cantidad=1, tipoDocumentos=3)  # mal: errata
cliente.caf.descargar(rut="1", tipoDocumento="33", cantidad=1)  # mal: texto en vez de entero
cliente.caf.descargar(rut="1", tipoDocumento=33, cantidad=1, ambiente=2)  # mal: ambiente es 0 o 1
cliente.caf.descargar(rut="1", tipoDocumento=33, cantidad=1, consultarSii="forzar")  # mal: nombre de Node
cliente.caf.descargar("1", 33, 1)  # mal: posicional
cliente.caf.descargar(rut="1", tipoDocumento=33, cantidad=1, opciones={"timeoutMs": 1})  # mal: opción en camelCase
cliente.caf.olvidar_memoria(rut="1", ambiente=0)  # mal: esta operación no recibe ambiente
cliente.certificaciones.stats()  # mal: stats está en v1
numero: int = cliente.caf.descargar(rut="1", tipoDocumento=33, cantidad=1)  # mal: devuelve str | None
"""
)


def _herramienta(modulo: str) -> None:
    proceso = subprocess.run([sys.executable, "-X", "utf8", "-c", f"import {modulo}"], capture_output=True, check=False)
    assert proceso.returncode == 0, f"Falta {modulo}: instale las dependencias de desarrollo (uv sync)."


def mypy(raiz: Path, *rutas: Path) -> str:
    _herramienta("mypy")
    proceso = subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            "-m",
            "mypy",
            "--strict",
            "--python-version=3.11",
            "--no-incremental",
            "--config-file=",
            "--show-error-codes",
            "--no-error-summary",
            *map(str, rutas),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=raiz,
        env={"MYPYPATH": str(raiz), "PATH": ""},
        check=False,
    )
    return proceso.stdout + proceso.stderr


def pyright(raiz: Path, *rutas: Path) -> str:
    _herramienta("pyright")
    configuracion = raiz / "pyrightconfig.json"
    configuracion.write_text(
        json.dumps({"typeCheckingMode": "strict", "pythonVersion": "3.11", "extraPaths": [str(raiz)]}), encoding="utf-8"
    )
    proceso = subprocess.run(
        [sys.executable, "-X", "utf8", "-m", "pyright", "-p", str(configuracion), *map(str, rutas)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=raiz,
        check=False,
    )
    return proceso.stdout + proceso.stderr


def lineas_con_error(salida: str, archivo: Path) -> set[int]:
    lineas: set[int] = set()
    for linea in salida.splitlines():
        nombres = f"(?:{re.escape(str(archivo))}|{re.escape(archivo.name)})"
        # En Windows, pyright escribe la unidad en minúscula (`c:\\...`): la ruta se compara sin mayúsculas.
        coincidencia = re.match(rf"\s*{nombres}:(\d+):(?:\d+)?:? ?-? ?error", linea, re.IGNORECASE)
        if coincidencia:
            lineas.add(int(coincidencia.group(1)))
    return lineas


@pytest.fixture(scope="module")
def raiz_de_tipos(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Una copia del paquete con lo commiteado, y los dos usos al lado."""
    raiz = tmp_path_factory.mktemp("tipos")
    shutil.copytree(RAIZ / "src" / "enrolamiento", raiz / "enrolamiento", ignore=shutil.ignore_patterns("__pycache__"))
    (raiz / "uso_correcto.py").write_text(USO_CORRECTO, encoding="utf-8")
    (raiz / "uso_incorrecto.py").write_text(USO_INCORRECTO, encoding="utf-8")
    return raiz


def marcadas() -> set[int]:
    return {i for i, linea in enumerate(USO_INCORRECTO.splitlines(), start=1) if "# mal" in linea}


def test_mypy_estricto_acepta_lo_generado_y_el_uso_correcto(raiz_de_tipos: Path) -> None:
    generados = raiz_de_tipos / "enrolamiento" / "_generated"
    salida = mypy(raiz_de_tipos, generados, raiz_de_tipos / "uso_correcto.py")

    assert "error" not in salida, salida


def test_mypy_estricto_rechaza_cada_uso_incorrecto(raiz_de_tipos: Path) -> None:
    archivo = raiz_de_tipos / "uso_incorrecto.py"
    salida = mypy(raiz_de_tipos, archivo)

    assert lineas_con_error(salida, archivo) == marcadas(), salida


def test_pyright_estricto_acepta_lo_generado_y_el_uso_correcto(raiz_de_tipos: Path) -> None:
    generados = raiz_de_tipos / "enrolamiento" / "_generated"
    salida = pyright(raiz_de_tipos, generados, raiz_de_tipos / "uso_correcto.py")

    assert "0 errors" in salida, salida


def test_pyright_estricto_rechaza_cada_uso_incorrecto(raiz_de_tipos: Path) -> None:
    archivo = raiz_de_tipos / "uso_incorrecto.py"
    salida = pyright(raiz_de_tipos, archivo)

    assert lineas_con_error(salida, archivo) == marcadas(), salida


def test_mypy_y_pyright_aceptan_lo_generado_desde_el_catalogo_minimo(tmp_path: Path) -> None:
    """El catálogo de prueba trae lo que el real no: un esquema que se nombra a sí mismo, claves que no son
    identificadores (sintaxis funcional), un objeto en línea, un enum de textos y una operación sin respuesta."""
    salida, codigo, carpeta = correr_con(catalogo(MINIMO), tmp_path)
    assert codigo == 0, salida
    raiz = paquete_temporal(carpeta, tmp_path)
    generados = raiz / "enrolamiento" / "_generated"

    salida_mypy = mypy(raiz, generados)
    salida_pyright = pyright(raiz, generados)

    assert "error" not in salida_mypy, salida_mypy
    assert "0 errors" in salida_pyright, salida_pyright
