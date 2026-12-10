"""Genera src/enrolamiento/_generated/ desde contract/catalog.json (guía 11).

Uso:
    python tools/generate.py           escribe los archivos y borra los .py de _generated/ que ya no genera.
    python tools/generate.py --check   no escribe: sale 1 y nombra los archivos si lo generado difiere de lo que hay.

Con --salida=<carpeta> escribe o compara en esa carpeta en vez de src/enrolamiento/_generated/, y con
--catalogo=<ruta> lee ese catálogo en vez de contract/catalog.json: las pruebas los usan para no tocar nunca los
archivos commiteados.

Sale con 2 si los argumentos no sirven, si el catálogo no tiene la forma esperada (formato 1, README de
sdk-conformance, «El catálogo») o si un nombre del catálogo no sirve en Python: un grupo o un método que es palabra
reservada o choca con un miembro del cliente, un parámetro que no es un identificador, es palabra reservada o se
llama `opciones` o `self`. Nunca renombra solo.

Los parámetros de ruta, query y cuerpo conservan el nombre del contrato (`tipoDocumento`); los de cabecera se llaman
como la cabecera, sin `X-` y en snake_case (`X-Consultar-Sii` → `consultar_sii`, guía 1).

La salida es determinista (los mismos bytes para el mismo catálogo: ordenada, UTF-8, `\\n`) y ya está en el formato
de `ruff format`, sin depender de ruff: lo que no cabe en el ancho se parte como lo parte ruff, con la coma final que
ruff respeta.

Hace lo mismo que `php tools/generate.php` del SDK de PHP. Sin dependencias: corre con cualquier Python 3.11 o más
nuevo, sin instalar nada.
"""

from __future__ import annotations

import ast
import json
import keyword
import os
import re
import sys
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

ENCABEZADO = "# Generado por tools/generate.py desde contract/catalog.json. No editar."
FORMATO_DEL_CATALOGO = 1
ANCHO = 120
USO = "Uso: python tools/generate.py [--check] [--salida=<carpeta>] [--catalogo=<ruta>]\n"

VERSION_VALIDA = re.compile(r"\d+\.\d+\.\d+(-[0-9A-Za-z.-]+)?\Z", re.ASCII)
IDENTIFICADOR = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z", re.ASCII)
# `x-sdk-group` y `x-sdk-name`: partes ASCII separadas por `.` o `_`.
NOMBRE_DEL_CATALOGO = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:[._][A-Za-z0-9]+)*\Z", re.ASCII)
CABECERA = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*\Z", re.ASCII)
PASO_A_MAYUSCULA = r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])"

# Las palabras reservadas y las suaves, fijas además de las del Python que corre el generador: un nombre no pasa con
# una versión y falla con otra, y la salida no depende de la versión.
_RESERVADAS_FIJAS = """
    False None True and as assert async await break class continue def del elif else except finally for from global
    if import in is lambda nonlocal not or pass raise return try while with yield _ case match type
"""
RESERVADAS = frozenset(_RESERVADAS_FIJAS.split()) | set(keyword.kwlist) | set(keyword.softkwlist)

# Los miembros públicos de ClienteEnrolamiento que no son grupos. Un grupo del primer nivel que se llame así (sin
# distinguir mayúsculas) sale con 2. Los nombres que empiezan con `_` se rechazan siempre.
MIEMBROS_DEL_CLIENTE = (
    "URL_DEL_SANDBOX",
    "VERSION",
    "VERSION_DEL_CONTRATO",
    "ambiente",
    "apikey",
    "cabeceras",
    "cerrar",
    "ejecutar",
    "espera_maxima_ms",
    "llamar",
    "max_reintentos",
    "timeout_ms",
    "transporte",
    "url_base",
    "usuario",
    "webhooks",
)

# Lo que el generador pone en cada clase de grupo además de sus métodos y subgrupos: `_ejecutor` y un
# `_grupo_<nombre>` por subgrupo. Un método o un subgrupo que se llame así chocaría.
MIEMBROS_DEL_GRUPO = ("ejecutor",)

# `opciones` es el argumento de las opciones de la llamada y `self`, el del método.
PARAMETROS_PROHIBIDOS = ("opciones", "self")

# Los nombres que importan o definen los módulos generados. Una clase generada (grupo, forma, enum) que se llame así
# chocaría con ellos.
NOMBRES_DE_LOS_MODULOS = (
    "Ejecutor",
    "Final",
    "GruposDelCliente",
    "Literal",
    "Mapping",
    "MappingProxyType",
    "NotRequired",
    "OPERACIONES",
    "OpcionesDeLlamada",
    "Operacion",
    "Parametro",
    "Protocol",
    "Reintentable",
    "TypedDict",
    "Unpack",
    "VERSION_DEL_CONTRATO",
    "annotations",
    "cast",
)

TIPOS_SIMPLES = {"texto": "str", "entero": "int", "numero": "float", "booleano": "bool", "cualquiera": "object"}
METODOS_HTTP = ("GET", "POST", "PUT", "DELETE")
CUERPOS = ("plano", "ninguno")
AMBIENTES = ("no", "query", "ruta")

# Caracteres que no van en un docstring generado: de control, de formato (los bidireccionales esconden código), de
# separación de línea o párrafo, sustitutos, de uso privado y sin asignar.
CATEGORIAS_FUERA = ("Cc", "Cf", "Cs", "Co", "Cn", "Zl", "Zp")


class ErrorDelCatalogo(Exception):
    """El catálogo no sirve: el generador sale con 2."""


# --------------------------------------------------------------------------------------------------------------------
# Principal
# --------------------------------------------------------------------------------------------------------------------


@dataclass
class Argumentos:
    comprobar: bool
    carpeta: Path
    mostrar: str
    catalogo: Path


def leer_argumentos(argumentos: Sequence[str]) -> Argumentos | None:
    raiz = Path(__file__).resolve().parent.parent
    resultado = Argumentos(
        comprobar=False,
        carpeta=raiz / "src" / "enrolamiento" / "_generated",
        mostrar="src/enrolamiento/_generated/",
        catalogo=raiz / "contract" / "catalog.json",
    )
    pendientes = list(argumentos)
    while pendientes:
        argumento = pendientes.pop(0)
        opcion, igual, valor = argumento.partition("=")
        if argumento == "--check":
            resultado.comprobar = True
            continue
        if not igual and pendientes and opcion in ("--salida", "--catalogo"):
            valor = pendientes.pop(0)
        if opcion not in ("--salida", "--catalogo") or valor == "":
            return None
        if opcion == "--salida":
            resultado.carpeta = Path(valor)
            resultado.mostrar = valor.rstrip("/\\") + "/"
        else:
            resultado.catalogo = Path(valor)
    return resultado


def principal(argumentos: Sequence[str]) -> int:
    leidos = leer_argumentos(argumentos)
    if leidos is None:
        sys.stderr.write(USO)
        return 2
    try:
        archivos = generar(leer_catalogo(leidos.catalogo))
    except ErrorDelCatalogo as e:
        sys.stderr.write(f"tools/generate.py: {e}\n")
        return 2

    carpeta, mostrar = leidos.carpeta, leidos.mostrar
    distintos = [
        relativo
        for relativo, contenido in archivos.items()
        if not (carpeta / relativo).is_file() or (carpeta / relativo).read_bytes() != contenido.encode("utf-8")
    ]
    sobrantes = [relativo for relativo in archivos_py(carpeta) if relativo not in archivos]

    if leidos.comprobar:
        for relativo in distintos:
            sys.stderr.write(f"difiere de lo que genera el catálogo: {mostrar}{relativo}\n")
        for relativo in sobrantes:
            sys.stderr.write(f"el generador no escribe este archivo: {mostrar}{relativo}\n")
        if distintos or sobrantes:
            sys.stderr.write("Corra «python tools/generate.py» y commitee el resultado.\n")
            return 1
        return 0

    try:
        for relativo in distintos:
            escribir(carpeta / relativo, archivos[relativo])
            sys.stdout.write(f"escrito {mostrar}{relativo}\n")
        for relativo in sobrantes:
            (carpeta / relativo).unlink()
            sys.stdout.write(f"borrado {mostrar}{relativo}\n")
    except OSError as e:
        sys.stderr.write(f"tools/generate.py: no se pudo escribir en {mostrar}: {e.strerror}\n")
        return 2
    return 0


def archivos_py(carpeta: Path) -> list[str]:
    """Los .py bajo la carpeta (sin `__pycache__`), relativos a ella con `/`, ordenados."""
    if not carpeta.is_dir():
        return []
    archivos: list[str] = []
    for actual, directorios, nombres in os.walk(carpeta):
        directorios[:] = sorted(d for d in directorios if d != "__pycache__")
        archivos.extend(
            (Path(actual) / nombre).relative_to(carpeta).as_posix() for nombre in nombres if nombre.endswith(".py")
        )
    return sorted(archivos)


def escribir(ruta: Path, contenido: str) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_bytes(contenido.encode("utf-8"))
    temporal.replace(ruta)


# --------------------------------------------------------------------------------------------------------------------
# El catálogo, leído y validado
# --------------------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Propiedad:
    tipo: dict[str, object]
    requerido: bool
    descripcion: str | None


@dataclass(frozen=True)
class Operacion:
    id: str
    grupo: tuple[str, ...]
    nombre: str
    resumen: str
    metodo: str
    ruta: str
    en_ruta: tuple[str, ...]
    en_query: tuple[str, ...]
    en_cabecera: dict[str, str]
    en_cuerpo: tuple[str, ...]
    cuerpo: str
    idempotente: bool
    irreversible: bool
    ambiente: str
    ambiente_obligatorio: bool
    query_fija: dict[str, str]
    reintentable: dict[str, tuple[str, ...]]
    parametros: dict[str, Propiedad]
    respuesta: dict[str, object] | None


@dataclass(frozen=True)
class ValorDeEnum:
    nombre: str
    valor: int | str
    descripcion: str | None


@dataclass(frozen=True)
class Enum:
    nombre: str
    descripcion: str | None
    tipo: str
    valores: tuple[ValorDeEnum, ...]


@dataclass(frozen=True)
class Esquema:
    descripcion: str | None
    propiedades: dict[str, Propiedad]


@dataclass(frozen=True)
class Catalogo:
    version: str
    operaciones: tuple[Operacion, ...]
    enums: tuple[Enum, ...]
    esquemas: dict[str, Esquema]


def como_objeto(valor: object) -> dict[str, object] | None:
    """Un objeto JSON (sus claves son siempre textos), o None."""
    return cast("dict[str, object]", valor) if isinstance(valor, dict) else None


def como_lista(valor: object) -> list[object] | None:
    return cast("list[object]", valor) if isinstance(valor, list) else None


def textos(valor: object) -> tuple[str, ...] | None:
    lista = como_lista(valor)
    if lista is None or not all(isinstance(v, str) for v in lista):
        return None
    return tuple(cast("list[str]", lista))


def mapa_de_textos(valor: object) -> dict[str, str] | None:
    objeto = como_objeto(valor)
    if objeto is None or not all(isinstance(v, str) for v in objeto.values()):
        return None
    return cast("dict[str, str]", objeto)


def texto_o_nulo(objeto: Mapping[str, object], campo: str) -> tuple[bool, str | None]:
    """(si está y es un texto o null, el valor)."""
    valor = objeto.get(campo, 0)
    if valor is None or isinstance(valor, str):
        return True, valor
    return False, None


def leer_catalogo(ruta: Path) -> Catalogo:
    problema: str | None = None
    crudo: object = None
    try:
        crudo = json.loads(ruta.read_text(encoding="utf-8"), parse_constant=_rechazar_constante)
    except (OSError, UnicodeDecodeError):
        problema = f"no se pudo leer {ruta} como UTF-8."
    except ValueError as e:
        problema = f"{ruta} no es JSON: {e}"
    if problema is not None:
        raise ErrorDelCatalogo(problema)
    return catalogo_de(crudo, ruta)


def _rechazar_constante(nombre: str) -> object:
    raise ValueError(f"{nombre} no es JSON")


def catalogo_de(crudo: object, ruta: Path) -> Catalogo:
    objeto = como_objeto(crudo)
    if objeto is None or type(objeto.get("formato")) is not int or objeto["formato"] != FORMATO_DEL_CATALOGO:
        raise ErrorDelCatalogo(f"{ruta} no es un catálogo de formato {FORMATO_DEL_CATALOGO}.")
    version = objeto.get("versionDelContrato")
    if not isinstance(version, str) or not VERSION_VALIDA.match(version):
        raise ErrorDelCatalogo("el catálogo no trae versionDelContrato como versión semver (1.19.0, 2.0.0-rc.1).")
    crudas = como_lista(objeto.get("operaciones"))
    if crudas is None:
        raise ErrorDelCatalogo("el catálogo no trae la lista operaciones.")
    problemas: list[str] = []
    operaciones: list[Operacion] = []
    for i, cruda in enumerate(crudas):
        op_objeto = como_objeto(cruda)
        id_ = op_objeto.get("id") if op_objeto is not None else None
        id_ = id_ if isinstance(id_, str) else f"#{i}"
        operacion, propios = operacion_de(cruda)
        problemas.extend(f"{id_}: {p}" for p in propios)
        if id_ in (o.id for o in operaciones):
            problemas.append(f"{id_}: está repetida.")
        if operacion is not None:
            operaciones.append(operacion)
    enums = como_lista(objeto.get("enums"))
    if enums is None:
        problemas.append("el catálogo no trae la lista enums.")
        enums = []
    leidos, propios = enums_de(enums)
    problemas.extend(propios)
    esquemas, propios = esquemas_de(objeto.get("esquemas"))
    problemas.extend(propios)
    if problemas:
        raise ErrorDelCatalogo("el catálogo tiene problemas:\n  " + "\n  ".join(problemas))
    return Catalogo(version, tuple(sorted(operaciones, key=lambda o: o.id)), leidos, esquemas)


def propiedades_de(valor: object, donde: str) -> tuple[dict[str, Propiedad], list[str]]:
    objeto = como_objeto(valor)
    if objeto is None:
        return {}, [f"{donde} no es un mapa."]
    propiedades: dict[str, Propiedad] = {}
    problemas: list[str] = []
    for nombre, cruda in sorted(objeto.items()):
        propiedad = como_objeto(cruda) or {}
        tipo = como_objeto(propiedad.get("tipo"))
        requerido = propiedad.get("requerido")
        bien, descripcion = texto_o_nulo(propiedad, "descripcion")
        if tipo is None or not isinstance(requerido, bool) or not bien:
            problemas.append(f"«{nombre}» en {donde} no trae «tipo», «requerido» y «descripcion».")
            continue
        propiedades[nombre] = Propiedad(tipo, requerido, descripcion)
    return propiedades, problemas


def operacion_de(cruda: object) -> tuple[Operacion | None, list[str]]:
    op = como_objeto(cruda)
    if op is None:
        return None, ["no es un objeto."]
    problemas: list[str] = []
    valores = valores_de_operacion(op, problemas)
    parametros, propios = propiedades_de(op.get("parametros"), "«parametros»")
    problemas.extend(propios)
    respuesta = op.get("respuesta", 0)
    if respuesta is not None and como_objeto(respuesta) is None:
        problemas.append("«respuesta» no es un tipo ni null.")
    reintentable = reintentable_de(op.get("reintentable"))
    if reintentable is None:
        problemas.append("«reintentable» no es {automatico, manual, nunca} con listas de textos.")
    if problemas or reintentable is None:
        return None, problemas
    return Operacion(
        id=str(valores["id"]),
        grupo=cast("tuple[str, ...]", valores["grupo"]),
        nombre=str(valores["nombre"]),
        resumen=str(op["resumen"]),
        metodo=str(valores["metodo"]),
        ruta=str(valores["ruta"]),
        en_ruta=cast("tuple[str, ...]", valores["enRuta"]),
        en_query=cast("tuple[str, ...]", valores["enQuery"]),
        en_cabecera=cast("dict[str, str]", valores["enCabecera"]),
        en_cuerpo=cast("tuple[str, ...]", valores["enCuerpo"]),
        cuerpo=str(valores["cuerpo"]),
        idempotente=valores["idempotente"] is True,
        irreversible=valores["irreversible"] is True,
        ambiente=str(valores["ambiente"]),
        ambiente_obligatorio=valores["ambienteObligatorio"] is True,
        query_fija=cast("dict[str, str]", valores["queryFija"]),
        reintentable=reintentable,
        parametros=parametros,
        respuesta=como_objeto(respuesta),
    ), []


def valores_de_operacion(op: Mapping[str, object], problemas: list[str]) -> dict[str, object]:
    """Los campos simples de una operación, ya revisados; anota en `problemas` los que no sirven."""
    valores: dict[str, object] = {}
    for campo in ("id", "nombre", "ruta"):
        valor = op.get(campo)
        if not isinstance(valor, str) or valor == "":
            problemas.append(f"«{campo}» no es un texto.")
        valores[campo] = valor
    for campo in ("grupo", "enRuta", "enQuery", "enCuerpo"):
        valores[campo] = textos(op.get(campo))
        if valores[campo] is None:
            problemas.append(f"«{campo}» no es una lista de textos.")
    for campo in ("enCabecera", "queryFija"):
        valores[campo] = mapa_de_textos(op.get(campo))
        if valores[campo] is None:
            problemas.append(f"«{campo}» no es un mapa de textos.")
    for campo in ("idempotente", "irreversible", "ambienteObligatorio"):
        valores[campo] = op.get(campo)
        if not isinstance(valores[campo], bool):
            problemas.append(f"«{campo}» no es un booleano.")
    for campo, permitidos in (("metodo", METODOS_HTTP), ("cuerpo", CUERPOS), ("ambiente", AMBIENTES)):
        valores[campo] = op.get(campo)
        if valores[campo] not in permitidos:
            problemas.append(f"«{campo}» no es uno de {', '.join(permitidos)}.")
    if not isinstance(op.get("resumen"), str):
        problemas.append("«resumen» no es un texto.")
    return valores


def reintentable_de(valor: object) -> dict[str, tuple[str, ...]] | None:
    objeto = como_objeto(valor)
    if objeto is None or sorted(objeto) != ["automatico", "manual", "nunca"]:
        return None
    listas = {clave: textos(objeto[clave]) for clave in ("automatico", "manual", "nunca")}
    if any(lista is None for lista in listas.values()):
        return None
    return cast("dict[str, tuple[str, ...]]", listas)


def enums_de(crudos: list[object]) -> tuple[tuple[Enum, ...], list[str]]:
    enums: list[Enum] = []
    problemas: list[str] = []
    clases: dict[str, str] = {}
    for i, crudo in enumerate(crudos):
        enum, propios = enum_de(crudo, i)
        problemas.extend(propios)
        if enum is None:
            continue
        clase = clase_de_enum(enum.nombre).lower()
        if clase in clases:
            problemas.append(
                f"{enum.nombre}: su clase se llama como la de {clases[clase]} (sin distinguir mayúsculas)."
            )
        clases[clase] = enum.nombre
        enums.append(enum)
    return tuple(sorted(enums, key=lambda e: e.nombre)), problemas


def enum_de(crudo: object, i: int) -> tuple[Enum | None, list[str]]:
    objeto = como_objeto(crudo) or {}
    nombre = objeto.get("nombre")
    if not isinstance(nombre, str) or not IDENTIFICADOR.match(nombre) or nombre.startswith("_"):
        return None, [f"enum #{i} ({nombre!r}): «nombre» no es un identificador de Python."]
    problemas: list[str] = []
    bien, descripcion = texto_o_nulo(objeto, "descripcion")
    if not bien:
        problemas.append(f"{nombre}: «descripcion» no es un texto ni null.")
    tipo = objeto.get("tipo", "entero")
    crudos = como_lista(objeto.get("valores"))
    if tipo not in ("entero", "texto") or not crudos:
        return None, [*problemas, f"{nombre}: «tipo» no es entero ni texto, o «valores» no es una lista con valores."]
    valores: list[ValorDeEnum] = []
    constantes: dict[str, str] = {}
    for j, crudo_valor in enumerate(crudos):
        valor = valor_de_enum(nombre, str(tipo), j, crudo_valor, constantes=constantes, problemas=problemas)
        if valor is not None:
            valores.append(valor)
    return Enum(nombre, descripcion, str(tipo), tuple(valores)), problemas


def valor_de_enum(
    nombre: str, tipo: str, j: int, crudo: object, *, constantes: dict[str, str], problemas: list[str]
) -> ValorDeEnum | None:
    valor = como_objeto(crudo) or {}
    nombre_del_valor = valor.get("nombre")
    if not isinstance(nombre_del_valor, str) or not IDENTIFICADOR.match(nombre_del_valor):
        problemas.append(f"{nombre}: el valor #{j} no tiene un «nombre» que sea identificador de Python.")
        return None
    donde = f"{nombre}.{nombre_del_valor}"
    constante = constante_de_enum(nombre_del_valor)
    if constante.startswith("_") or constante in constantes:
        problemas.append(f"{donde}: da la constante {constante}, que empieza con _ o ya da otro valor.")
    constantes[constante] = nombre_del_valor
    dato = valor.get("valor")
    if (type(dato) is not int) if tipo == "entero" else not isinstance(dato, str):
        problemas.append(f"{donde}: «valor» no es un {tipo}, como dice «tipo».")
    bien, descripcion = texto_o_nulo(valor, "descripcion")
    if not bien:
        problemas.append(f"{donde}: «descripcion» no es un texto ni null.")
    return ValorDeEnum(nombre_del_valor, dato, descripcion) if isinstance(dato, (int, str)) else None


def esquemas_de(valor: object) -> tuple[dict[str, Esquema], list[str]]:
    objeto = como_objeto(valor)
    if objeto is None:
        return {}, ["el catálogo no trae el mapa esquemas."]
    esquemas: dict[str, Esquema] = {}
    problemas: list[str] = []
    for nombre, crudo in sorted(objeto.items()):
        esquema = como_objeto(crudo) or {}
        bien, descripcion = texto_o_nulo(esquema, "descripcion")
        propiedades, propios = propiedades_de(esquema.get("propiedades"), f"el esquema {nombre}")
        problemas.extend(propios)
        if not bien:
            problemas.append(f"esquema {nombre}: «descripcion» no es un texto ni null.")
        esquemas[nombre] = Esquema(descripcion, propiedades)
    return esquemas, problemas


def clase_de_enum(nombre: str) -> str:
    """La clase de un enum: el nombre del contrato, con el sufijo `Enum` si es una palabra reservada o un nombre de
    los módulos generados (`None` → `NoneEnum`)."""
    return nombre + "Enum" if nombre in RESERVADAS or nombre in NOMBRES_DE_LOS_MODULOS else nombre


def constante_de_enum(nombre: str) -> str:
    """`EnProgreso` → `EN_PROGRESO`, `VerificacionSII` → `VERIFICACION_SII` (PEP 8: constantes en mayúsculas)."""
    return re.sub(PASO_A_MAYUSCULA, "_", nombre).upper()


# --------------------------------------------------------------------------------------------------------------------
# Nombres
# --------------------------------------------------------------------------------------------------------------------


def serpiente(nombre: str) -> str | None:
    """`anulacion_masiva.anular` → `anulacion_masiva_anular`; `detalleFolios` → `detalle_folios`. Un punto, un guion
    bajo o un paso de minúscula a mayúscula separan las partes, como compara el catálogo. None si no es un nombre
    del catálogo."""
    if not NOMBRE_DEL_CATALOGO.match(nombre):
        return None
    partes = [parte for trozo in re.split(r"[._]", nombre) for parte in re.split(PASO_A_MAYUSCULA, trozo)]
    return "_".join(p.lower() for p in partes)


def pascal(nombre: str) -> str:
    return "".join(p[:1].upper() + p[1:] for p in re.split(r"[^A-Za-z0-9]+", nombre) if p)


def nombre_de_cabecera(cabecera: str) -> str | None:
    """`X-Consultar-Sii` → `consultar_sii`: el parámetro se llama como la cabecera, sin `X-`, en la convención del
    lenguaje (guía 1). None si la cabecera no son palabras ASCII separadas por guiones."""
    if not CABECERA.match(cabecera):
        return None
    partes = cabecera.split("-")
    if len(partes) > 1 and partes[0] in ("X", "x"):
        partes = partes[1:]
    return "_".join(p.lower() for p in partes)


def esta_en(nombre: str, lista: Iterable[str]) -> bool:
    return nombre.lower() in (n.lower() for n in lista)


# --------------------------------------------------------------------------------------------------------------------
# Grupos y métodos
# --------------------------------------------------------------------------------------------------------------------


@dataclass
class Metodo:
    nombre: str
    op: Operacion
    params: str
    """El nombre del TypedDict de sus parámetros."""
    parametros: dict[str, Propiedad]
    """Los parámetros por su nombre en Python (los de cabecera ya renombrados)."""
    en_cabecera: dict[str, str]


@dataclass
class Grupo:
    ruta: tuple[str, ...]
    clase: str
    subgrupos: dict[str, Grupo] = field(default_factory=dict[str, "Grupo"])
    metodos: dict[str, Metodo] = field(default_factory=dict[str, Metodo])

    @property
    def acceso(self) -> str:
        return "cliente." + ".".join(self.ruta)


def arbol_de_grupos(operaciones: Sequence[Operacion]) -> Grupo:
    """El árbol de grupos (`x-sdk-group`). Sale con 2 si un nombre no sirve o choca: nunca se renombra solo."""
    raiz = Grupo(ruta=(), clase="")
    problemas: list[str] = []
    clases: dict[str, str] = {}
    for op in operaciones:
        try:
            nodo = nodo_del_grupo(raiz, op, clases)
            nodo.metodos[metodo_de(nodo, op)] = metodo_de_operacion(nodo, op)
        except ErrorDelCatalogo as e:
            problemas.append(f"{op.id}: {e}")
    pendientes = [raiz]
    while pendientes:
        nodo = pendientes.pop()
        for propiedad, subgrupo in nodo.subgrupos.items():
            if esta_en(propiedad, nodo.metodos):
                problemas.append(f"`{subgrupo.acceso}`: el subgrupo `{propiedad}` se llama como un método de su grupo.")
            pendientes.append(subgrupo)
    if not raiz.subgrupos and not problemas:
        problemas.append("el catálogo no trae operaciones.")
    if problemas:
        raise ErrorDelCatalogo("los grupos y los métodos tienen problemas:\n  " + "\n  ".join(problemas))
    return ordenar(raiz)


def nodo_del_grupo(raiz: Grupo, op: Operacion, clases: dict[str, str]) -> Grupo:
    if not op.grupo:
        raise ErrorDelCatalogo("«grupo» está vacío.")
    nodo = raiz
    for segmento in op.grupo:
        propiedad = serpiente(segmento)
        if propiedad is None:
            raise ErrorDelCatalogo(f"el grupo «{segmento}» no da un nombre de atributo de Python.")
        if propiedad not in nodo.subgrupos:
            problema = problema_de_nombre_de_grupo(propiedad, nodo, clases)
            if problema is not None:
                raise ErrorDelCatalogo(problema)
            ruta = (*nodo.ruta, propiedad)
            clase = "".join(pascal(p) for p in ruta)
            clases[clase.lower()] = ".".join(ruta)
            nodo.subgrupos[propiedad] = Grupo(ruta=ruta, clase=clase)
        nodo = nodo.subgrupos[propiedad]
    return nodo


def problema_de_nombre_de_grupo(propiedad: str, nodo: Grupo, clases: Mapping[str, str]) -> str | None:
    clase = "".join(pascal(p) for p in (*nodo.ruta, propiedad))
    miembros = MIEMBROS_DEL_CLIENTE if nodo.ruta == () else MIEMBROS_DEL_GRUPO
    problemas = [
        (propiedad in RESERVADAS, f"el grupo `{propiedad}` es una palabra reservada de Python."),
        (esta_en(propiedad, miembros), f"el grupo `{propiedad}` choca con un miembro del cliente o de su grupo."),
        (esta_en(propiedad, nodo.subgrupos), f"el grupo `{propiedad}` se llama como otro (sin distinguir mayúsculas)."),
        (clase.lower() in clases, f"la clase de grupo `{clase}` ya la usa el grupo `{clases.get(clase.lower())}`."),
        (esta_en(clase, NOMBRES_DE_LOS_MODULOS), f"la clase de grupo `{clase}` es un nombre de los módulos generados."),
    ]
    return next((mensaje for hay, mensaje in problemas if hay), None)


def metodo_de(nodo: Grupo, op: Operacion) -> str:
    metodo = serpiente(op.nombre)
    if metodo is None:
        raise ErrorDelCatalogo(f"el nombre «{op.nombre}» no da un nombre de método de Python.")
    if metodo in RESERVADAS:
        raise ErrorDelCatalogo(f"el método `{metodo}` es una palabra reservada de Python.")
    if esta_en(metodo, MIEMBROS_DEL_GRUPO) or esta_en(metodo, nodo.metodos):
        raise ErrorDelCatalogo(f"el método `{metodo}` ya existe en su grupo.")
    return metodo


def metodo_de_operacion(nodo: Grupo, op: Operacion) -> Metodo:
    nombre = metodo_de(nodo, op)
    parametros, en_cabecera = parametros_en_python(op)
    return Metodo(nombre, op, nodo.clase + pascal(nombre) + "Params", parametros, en_cabecera)


def parametros_en_python(op: Operacion) -> tuple[dict[str, Propiedad], dict[str, str]]:
    """Los parámetros de la operación por su nombre en Python. Los de cabecera se renombran por la cabecera
    (`consultarSii` → `consultar_sii`, guía 1); los demás conservan el nombre del contrato."""
    renombre: dict[str, str] = {}
    problemas: list[str] = []
    for clave, cabecera in sorted(op.en_cabecera.items()):
        nombre = nombre_de_cabecera(cabecera)
        if nombre is None:
            problemas.append(f"la cabecera «{cabecera}» no da un nombre de parámetro de Python.")
        elif clave not in op.parametros:
            problemas.append(f"«enCabecera» nombra «{clave}», que no está en «parametros».")
        else:
            renombre[clave] = nombre
    resultado: dict[str, Propiedad] = {}
    cabeceras: dict[str, str] = {}
    for clave, parametro in op.parametros.items():
        nombre = renombre.get(clave, clave)
        problema = problema_de_parametro(nombre, clave, resultado)
        if problema is not None:
            problemas.append(problema)
            continue
        resultado[nombre] = parametro
        if clave in renombre:
            cabeceras[nombre] = op.en_cabecera[clave]
    if problemas:
        raise ErrorDelCatalogo(" ".join(problemas))
    return dict(sorted(resultado.items())), dict(sorted(cabeceras.items()))


def problema_de_parametro(nombre: str, clave: str, otros: Mapping[str, object]) -> str | None:
    problemas = [
        (
            not IDENTIFICADOR.match(nombre) or nombre.startswith("__"),
            f"el parámetro «{nombre}» no es un identificador de Python.",
        ),
        (nombre in RESERVADAS, f"el parámetro `{nombre}` es una palabra reservada de Python."),
        (nombre in PARAMETROS_PROHIBIDOS, f"el parámetro `{nombre}` choca con el argumento `{nombre}` del método."),
        (nombre in otros, f"el parámetro `{nombre}` (de «{clave}») se llama como otro parámetro."),
    ]
    return next((mensaje for hay, mensaje in problemas if hay), None)


def ordenar(grupo: Grupo) -> Grupo:
    grupo.subgrupos = {k: ordenar(v) for k, v in sorted(grupo.subgrupos.items())}
    grupo.metodos = dict(sorted(grupo.metodos.items()))
    return grupo


def todos_los_grupos(grupo: Grupo) -> list[Grupo]:
    resultado: list[Grupo] = []
    for subgrupo in grupo.subgrupos.values():
        resultado += [subgrupo, *todos_los_grupos(subgrupo)]
    return resultado


# --------------------------------------------------------------------------------------------------------------------
# Textos y literales
# --------------------------------------------------------------------------------------------------------------------


def texto_de_doc(texto: str) -> str:
    """Un texto del catálogo listo para ir dentro de un docstring: sin caracteres de control ni de formato (ni los
    bidireccionales que esconden código), con las barras invertidas dobladas y las comillas dobles escapadas (no
    puede cerrar el docstring ni terminar en una comilla), saltos de línea `\\n` y sin blancos al final de línea."""
    texto = texto.replace("\r\n", "\n").replace("\r", "\n").replace("\t", " ")
    texto = "".join(c for c in texto if c == "\n" or unicodedata.category(c) not in CATEGORIAS_FUERA)
    texto = texto.replace("\\", "\\\\").replace('"', '\\"')
    lineas = [linea.rstrip(" ") for linea in texto.split("\n")]
    while lineas and not lineas[0].strip(" "):
        lineas.pop(0)
    while lineas and not lineas[-1].strip(" "):
        lineas.pop()
    return "\n".join(lineas)


def parrafo(texto: str, primera: int, resto: int, sangria_continuacion: str = "") -> list[str]:
    """Un texto saneado partido en líneas de a lo sumo `primera` caracteres la primera y `resto` las demás (sin
    contar `sangria_continuacion`, que llevan las siguientes a la primera). Solo se parte en espacios: una palabra
    más larga que el ancho queda entera. Las líneas del texto se respetan, con su sangría."""
    resultado: list[str] = []
    for linea in texto_de_doc(texto).split("\n"):
        if not linea:
            resultado.append("")
            continue
        sangria = " " * (len(linea) - len(linea.lstrip(" ")))
        ancho = primera if not resultado else resto
        resultado += [
            sangria + parte for parte in envolver(linea.lstrip(" "), ancho - len(sangria), resto - len(sangria))
        ]
    return [resultado[0], *((sangria_continuacion + linea if linea else "") for linea in resultado[1:])]


def envolver(texto: str, primera: int, resto: int) -> list[str]:
    lineas: list[str] = []
    actual = ""
    for palabra in texto.split(" "):
        if not palabra:
            continue
        ancho = primera if not lineas else resto
        if actual and len(actual) + 1 + len(palabra) > ancho:
            lineas.append(actual)
            actual = palabra
        else:
            actual = f"{actual} {palabra}" if actual else palabra
    return [*lineas, actual]


def docstring(lineas: Sequence[str], sangria: str) -> str:
    """Un docstring con esas líneas (ya saneadas, sin la sangría del bloque), en el formato de ruff."""
    if len(lineas) == 1:
        return f'{sangria}"""{lineas[0]}"""\n'
    cuerpo = "".join((sangria + linea if linea else "") + "\n" for linea in lineas[1:])
    return f'{sangria}"""{lineas[0]}\n{cuerpo}{sangria}"""\n'


def literal_de_texto(texto: str) -> str:
    """Un texto como literal de Python, con las comillas que elige ruff: dobles, salvo que el texto traiga más
    comillas dobles que simples."""
    comilla = "'" if texto.count('"') > texto.count("'") else '"'
    partes: list[str] = []
    for caracter in texto:
        if caracter in ("\\", comilla):
            partes.append("\\" + caracter)
        elif caracter.isprintable() and unicodedata.category(caracter) not in CATEGORIAS_FUERA:
            partes.append(caracter)
        elif ord(caracter) <= 0xFF:
            partes.append(f"\\x{ord(caracter):02x}")
        elif ord(caracter) <= 0xFFFF:
            partes.append(f"\\u{ord(caracter):04x}")
        else:
            partes.append(f"\\U{ord(caracter):08x}")
    return comilla + "".join(partes) + comilla


class Crudo(str):
    """Código que va tal cual en un literal."""

    __slots__ = ()


class Tupla(tuple[object, ...]):
    """Una lista del catálogo que se escribe como tupla."""

    __slots__ = ()


@dataclass
class Llamada:
    funcion: str
    argumentos: list[tuple[str, object]]
    partida: bool = False
    """Siempre en varias líneas, con coma final (ruff respeta la coma final)."""


def en_linea(valor: object) -> str:
    if isinstance(valor, Crudo):
        texto = str.__str__(valor)
    elif isinstance(valor, str):
        texto = literal_de_texto(valor)
    elif valor is None or isinstance(valor, (bool, int)):
        texto = repr(valor)
    elif isinstance(valor, Tupla):
        texto = "(" + ", ".join(en_linea(v) for v in valor) + ("," if len(valor) == 1 else "") + ")"
    elif isinstance(valor, list):
        texto = "[" + ", ".join(en_linea(v) for v in cast("list[object]", valor)) + "]"
    elif isinstance(valor, dict):
        pares = cast("dict[object, object]", valor).items()
        texto = "{" + ", ".join(f"{en_linea(k)}: {en_linea(v)}" for k, v in pares) + "}"
    elif isinstance(valor, Llamada):
        texto = valor.funcion + "(" + ", ".join(f"{k}={en_linea(v)}" for k, v in valor.argumentos) + ")"
    else:
        raise ErrorDelCatalogo(f"valor sin literal en el catálogo: {type(valor).__name__}.")
    return texto


def elementos_de(valor: object) -> tuple[str, str, list[tuple[str, object]]] | None:
    """(apertura, cierre, [(prefijo, elemento)]) de un valor que se puede partir; None si no se puede."""
    if isinstance(valor, Llamada):
        return valor.funcion + "(", ")", [(f"{k}=", v) for k, v in valor.argumentos]
    if isinstance(valor, dict) and valor:
        pares = cast("dict[object, object]", valor).items()
        return "{", "}", [(en_linea(k) + ": ", v) for k, v in pares]
    if isinstance(valor, Tupla) and valor:
        return "(", ")", [("", v) for v in valor]
    if isinstance(valor, list) and valor:
        return "[", "]", [("", v) for v in cast("list[object]", valor)]
    return None


def literal(valor: object, prefijo: str, sufijo: str, nivel: int) -> str:
    """`prefijo + valor + sufijo` en una línea si cabe en el ancho; si no, el valor partido como lo parte ruff: un
    elemento por línea, con coma final, y cada elemento otra vez en una línea si cabe."""
    sangria = "    " * nivel
    partes = elementos_de(valor)
    linea = sangria + prefijo + en_linea(valor) + sufijo
    partida = isinstance(valor, Llamada) and valor.partida
    if partes is None or (len(linea) <= ANCHO and not partida):
        return linea + "\n"
    apertura, cierre, elementos = partes
    texto = sangria + prefijo + apertura + "\n"
    texto += "".join(literal(elemento, clave, ",", nivel + 1) for clave, elemento in elementos)
    return texto + sangria + cierre + sufijo + "\n"


# --------------------------------------------------------------------------------------------------------------------
# Tipos
# --------------------------------------------------------------------------------------------------------------------


@dataclass
class Campo:
    clave: str
    python: str
    requerido: bool
    descripcion: str | None


@dataclass
class Forma:
    """Un TypedDict de `tipos.py`."""

    nombre: str
    descripcion: list[str]
    campos: list[Campo]
    total: bool


class Tipos:
    """Traduce los tipos del catálogo a anotaciones de Python y junta los TypedDict que hacen falta.

    - `texto` es `str` (también con `valores`: un valor nuevo de la API no rompe el análisis estático), `entero` es
      `int`, `numero` es `float`, `booleano` es `bool` y `cualquiera` es `object`.
    - Un `enum` es `int` o `str`, según su `tipo`; nunca una unión de literales.
    - `lista` es `list[X]` y `mapa` (con `claves` o sin ellas) es `dict[str, X]`.
    - `ref` es el TypedDict de su esquema (abierto: `total=False`); un `objeto` en línea, un TypedDict con el nombre
      de donde aparece (`Respaldo` + `documentos` → `RespaldoDocumentos`).
    - `anulable` agrega `| None`.
    """

    def __init__(self, catalogo: Catalogo) -> None:
        self.esquemas = catalogo.esquemas
        self.enums = {e.nombre: e.tipo for e in catalogo.enums}
        self.formas: dict[str, Forma] = {}

    def de(self, tipo: object, base: str) -> tuple[str, bool]:
        """(anotación, si nombra un TypedDict)."""
        objeto = como_objeto(tipo)
        if objeto is None:
            raise ErrorDelCatalogo("un tipo que no es un objeto.")
        t, nombre, nombra = objeto.get("t"), objeto.get("nombre"), False
        if isinstance(t, str) and t in TIPOS_SIMPLES:
            python = TIPOS_SIMPLES[t]
        elif t == "enum" and isinstance(nombre, str) and nombre in self.enums:
            python = "int" if self.enums[nombre] == "entero" else "str"
        elif t in ("lista", "mapa"):
            interior, nombra = self.de(objeto.get("de"), base)
            python = f"list[{interior}]" if t == "lista" else f"dict[str, {interior}]"
        elif t == "ref" and isinstance(nombre, str) and nombre in self.esquemas:
            python, nombra = nombre, True
        elif t == "objeto":
            propiedades, problemas = propiedades_de(objeto.get("propiedades"), f"el objeto en línea de `{base}`")
            if problemas:
                raise ErrorDelCatalogo(" ".join(problemas))
            self.forma(base, None, propiedades, total=False)
            python, nombra = base, True
        elif t in ("enum", "ref"):
            raise ErrorDelCatalogo(f"{t} a algo que no está en el catálogo: {json.dumps(nombre)}.")
        else:
            raise ErrorDelCatalogo(f"tipo desconocido en el catálogo: {json.dumps(t)}.")
        if objeto.get("anulable") is True and python != "object":
            python += " | None"
        return python, nombra

    def forma(
        self,
        nombre: str,
        descripcion: str | None,
        propiedades: Mapping[str, Propiedad],
        *,
        total: bool,
        fijos: Mapping[str, str] | None = None,
    ) -> None:
        if nombre in self.formas or nombre in NOMBRES_DE_LOS_MODULOS or nombre in RESERVADAS:
            raise ErrorDelCatalogo(f"la forma `{nombre}` choca con otra o con un nombre de los módulos generados.")
        forma = Forma(nombre, [], [], total)
        self.formas[nombre] = forma
        if descripcion is not None and texto_de_doc(descripcion):
            forma.descripcion = parrafo(descripcion, ANCHO - 10, ANCHO - 4)
        for clave, propiedad in sorted(propiedades.items()):
            if fijos is not None and clave in fijos:
                python, nombra = fijos[clave], False
            else:
                python, nombra = self.de(propiedad.tipo, nombre + pascal(clave))
            if nombra:
                # Sin `from __future__ import annotations` (rompería `__required_keys__` en 3.11): un TypedDict que
                # se nombra a sí mismo o a uno de más abajo va entre comillas.
                python = literal_de_texto(python)
            forma.campos.append(Campo(clave, python, propiedad.requerido, propiedad.descripcion))


def clave_de_clase(clave: str) -> bool:
    """Si la clave puede ir como campo en la sintaxis de clase de TypedDict: un identificador ASCII que no es palabra
    reservada ni empieza con `__` (que Python renombraría)."""
    return bool(IDENTIFICADOR.match(clave)) and not keyword.iskeyword(clave) and not clave.startswith("__")


def generar_forma(forma: Forma) -> str:
    anotaciones = [f"NotRequired[{c.python}]" if forma.total and not c.requerido else c.python for c in forma.campos]
    if not all(clave_de_clase(c.clave) for c in forma.campos):
        # Una clave que no es un identificador: la sintaxis funcional, sin descripciones por campo.
        mapa = {c.clave: Crudo(anotacion) for c, anotacion in zip(forma.campos, anotaciones, strict=True)}
        argumentos: list[tuple[str, object]] = [("", forma.nombre), ("", mapa)]
        if not forma.total:
            argumentos.append(("total=", Crudo("False")))
        texto = f"{forma.nombre} = TypedDict(\n"
        texto += "".join(literal(valor, prefijo, ",", 1) for prefijo, valor in argumentos) + ")\n"
        return texto + (docstring(forma.descripcion, "") if forma.descripcion else "")
    base = "TypedDict" if forma.total else "TypedDict, total=False"
    bloques: list[str] = []
    if forma.descripcion:
        bloques.append(docstring(forma.descripcion, "    "))
    campos = ""
    for campo, anotacion in zip(forma.campos, anotaciones, strict=True):
        campos += f"    {campo.clave}: {anotacion}\n"
        if campo.descripcion is not None and texto_de_doc(campo.descripcion):
            campos += docstring(parrafo(campo.descripcion, ANCHO - 10, ANCHO - 4), "    ")
    if campos:
        bloques.append(campos)
    return f"class {forma.nombre}({base}):\n" + ("\n".join(bloques) or "    pass\n")


# --------------------------------------------------------------------------------------------------------------------
# Archivos
# --------------------------------------------------------------------------------------------------------------------


def generar(catalogo: Catalogo) -> dict[str, str]:
    raiz = arbol_de_grupos(catalogo.operaciones)
    tipos = Tipos(catalogo)
    problemas: list[str] = []
    for nombre, esquema in catalogo.esquemas.items():
        try:
            if not IDENTIFICADOR.match(nombre) or nombre.startswith("_"):
                raise ErrorDelCatalogo("el nombre no es un identificador de Python.")
            tipos.forma(nombre, esquema.descripcion, esquema.propiedades, total=False)
        except ErrorDelCatalogo as e:
            problemas.append(f"esquema {nombre}: {e}")
    retornos: dict[str, str] = {}
    for grupo in todos_los_grupos(raiz):
        for metodo in grupo.metodos.values():
            try:
                retornos[metodo.op.id] = tipos_del_metodo(tipos, grupo, metodo)
            except ErrorDelCatalogo as e:
                problemas.append(f"{metodo.op.id}: {e}")
    clases_de_grupos = {g.clase for g in todos_los_grupos(raiz)}
    clases_de_enums = {clase_de_enum(e.nombre) for e in catalogo.enums}
    problemas += [
        f"la forma `{n}` se llama como una clase de grupo." for n in sorted(clases_de_grupos & set(tipos.formas))
    ]
    problemas += [
        f"el enum `{n}` se llama como una forma o una clase de grupo."
        for n in sorted(clases_de_enums & (set(tipos.formas) | clases_de_grupos))
    ]
    if problemas:
        raise ErrorDelCatalogo("los tipos tienen problemas:\n  " + "\n  ".join(problemas))

    archivos = {
        "__init__.py": generar_init(catalogo.version),
        "enums.py": generar_enums(catalogo.enums),
        "grupos.py": generar_grupos(raiz, retornos, tipos),
        "opciones.py": OPCIONES,
        "operaciones.py": generar_operaciones(catalogo.version, raiz),
        "tipos.py": generar_tipos(tipos),
    }
    for relativo, contenido in archivos.items():
        try:
            ast.parse(contenido, filename=relativo)
        except SyntaxError as e:  # Una red: el saneamiento no debería dejar pasar nada.
            mensaje = f"{relativo} no compila ({e.msg}, línea {e.lineno})."
        else:
            continue
        raise ErrorDelCatalogo(mensaje)
    return archivos


def tipos_del_metodo(tipos: Tipos, grupo: Grupo, metodo: Metodo) -> str:
    """Crea el TypedDict de los parámetros del método y devuelve la anotación de su respuesta."""
    parametros = dict(metodo.parametros)
    fijos: dict[str, str] = {}
    if metodo.op.ambiente != "no":
        # Opcional (puede venir del cliente) y 0 o 1 (guía 2), como lo valida el núcleo.
        anterior = parametros.get("ambiente")
        parametros["ambiente"] = Propiedad(
            {"t": "enum", "nombre": "Ambiente"}, requerido=False, descripcion=anterior.descripcion if anterior else None
        )
        fijos["ambiente"] = "Literal[0, 1]"
    else:
        parametros.pop("ambiente", None)
    tipos.forma(
        metodo.params, f"Los parámetros de `{grupo.acceso}.{metodo.nombre}()`.", parametros, total=True, fijos=fijos
    )
    if metodo.op.respuesta is None:
        return "None"
    # `None` también si la API responde 2xx sin cuerpo.
    python, _ = tipos.de({**metodo.op.respuesta, "anulable": True}, grupo.clase + pascal(metodo.nombre) + "Respuesta")
    return python


def generar_init(version: str) -> str:
    return (
        f"{ENCABEZADO}\n"
        f'"""Lo que se genera desde el catálogo del contrato {version}.\n\n'
        'Nada de acá es público salvo lo que `enrolamiento` exporta.\n"""\n'
    )


OPCIONES = f'''{ENCABEZADO}
"""Las opciones de una llamada y lo que los grupos necesitan del cliente."""

from collections.abc import Mapping
from typing import Protocol, TypedDict

from enrolamiento._nucleo.operacion import Operacion


class OpcionesDeLlamada(TypedDict, total=False):
    """Las opciones de una sola llamada (guía 1): pisan las del cliente."""

    timeout_ms: int
    """Tope total de cada intento, en milisegundos."""
    max_reintentos: int
    """Cuántas veces, como máximo, se reintenta lo que el contrato deja reintentar."""
    cabeceras: Mapping[str, str]
    """Cabeceras HTTP que se agregan al pedido."""


class Ejecutor(Protocol):
    """Lo que un grupo necesita del cliente: ejecutar una operación."""

    def ejecutar(
        self,
        operacion: Operacion,
        params: Mapping[str, object],
        opciones: OpcionesDeLlamada | None,
        /,
    ) -> object:
        """Valida, envía y devuelve la respuesta decodificada (None sin cuerpo)."""
        ...
'''


def generar_operaciones(version: str, raiz: Grupo) -> str:
    metodos = sorted((m for g in todos_los_grupos(raiz) for m in g.metodos.values()), key=lambda m: m.op.id)
    texto = f'''{ENCABEZADO}
"""Las {len(metodos)} operaciones del contrato {version}, por `operationId`.

Los alias (`x-alias-de`) no están. Los parámetros que van en una cabecera se llaman como la cabecera, sin `X-` y en
snake_case (guía 1); los demás conservan el nombre del contrato.
"""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final

from enrolamiento._nucleo.operacion import Operacion, Parametro, Reintentable

VERSION_DEL_CONTRATO: Final = {literal_de_texto(version)}
"""`info.version` del contrato del que se generó este SDK."""

_TODAS: Final[dict[str, Operacion]] = {{
'''
    for metodo in metodos:
        op = metodo.op
        parametros = {
            nombre: Llamada("Parametro", [("requerido", p.requerido), ("tipo", ordenar_json(p.tipo))])
            for nombre, p in metodo.parametros.items()
        }
        reintentable = Llamada(
            "Reintentable", [(k, Tupla(op.reintentable[k])) for k in ("automatico", "manual", "nunca")], partida=True
        )
        argumentos: list[tuple[str, object]] = [
            ("id", op.id),
            ("grupo", Tupla(op.grupo)),
            ("nombre", op.nombre),
            ("metodo", op.metodo),
            ("ruta", op.ruta),
            ("en_ruta", Tupla(op.en_ruta)),
            ("en_query", Tupla(op.en_query)),
            ("en_cabecera", metodo.en_cabecera),
            ("en_cuerpo", Tupla(op.en_cuerpo)),
            ("cuerpo", op.cuerpo),
            ("idempotente", op.idempotente),
            ("irreversible", op.irreversible),
            ("ambiente", op.ambiente),
            ("ambiente_obligatorio", op.ambiente_obligatorio),
            ("query_fija", dict(sorted(op.query_fija.items()))),
            ("reintentable", reintentable),
            ("parametros", parametros),
        ]
        texto += literal(Llamada("Operacion", argumentos, partida=True), literal_de_texto(op.id) + ": ", ",", 1)
    return (
        texto
        + '''}

OPERACIONES: Final[Mapping[str, Operacion]] = MappingProxyType(_TODAS)
"""Las operaciones por `operationId`, de solo lectura."""
'''
    )


def ordenar_json(valor: object) -> object:
    """Un valor del catálogo con las claves de todo objeto ordenadas."""
    objeto, lista = como_objeto(valor), como_lista(valor)
    if objeto is not None:
        return {k: ordenar_json(v) for k, v in sorted(objeto.items())}
    if lista is not None:
        return [ordenar_json(v) for v in lista]
    return valor


def generar_enums(enums: Sequence[Enum]) -> str:
    clases: list[str] = []
    for enum in enums:
        clase = clase_de_enum(enum.nombre)
        tipo = "enteros" if enum.tipo == "entero" else "textos"
        aviso = (
            f"Los valores del enum `{enum.nombre}` del contrato. La API los envía y los recibe como {tipo}, y puede"
            " sumar otros: compare con estas constantes sin suponer que la lista está completa. Son"
            f" {tipo} comunes: lo que llega de la API se devuelve crudo, sin convertir."
        )
        lineas: list[str] = []
        if enum.descripcion is not None and texto_de_doc(enum.descripcion):
            lineas += [*parrafo(enum.descripcion, ANCHO - 10, ANCHO - 4), "", *parrafo(aviso, ANCHO - 4, ANCHO - 4)]
        else:
            lineas += parrafo(aviso, ANCHO - 10, ANCHO - 4)
        if clase != enum.nombre:
            sufijo = f"Lleva el sufijo `Enum` porque `{enum.nombre}` no puede nombrar una clase en este módulo."
            lineas += ["", *parrafo(sufijo, ANCHO - 4, ANCHO - 4)]
        texto = f"class {clase}:\n" + docstring(lineas, "    ") + "\n    __slots__ = ()\n\n"
        for valor in enum.valores:
            texto += f"    {constante_de_enum(valor.nombre)}: Final = {en_linea(valor.valor)}\n"
            if valor.descripcion is not None and texto_de_doc(valor.descripcion):
                texto += docstring(parrafo(valor.descripcion, ANCHO - 10, ANCHO - 4), "    ")
        clases.append(texto)
    return f'''{ENCABEZADO}
"""Constantes con nombre para los valores de los enums del contrato (guía 4).

Son `int` o `str` comunes, no miembros de `enum.Enum`: sirven para escribir (`ambiente=Ambiente.HOMOLOGACION`), y lo
que llega de la API se devuelve tal cual, así que un valor nuevo nunca lanza.
"""

from typing import Final


''' + "\n\n".join(clases)


def generar_tipos(tipos: Tipos) -> str:
    formas = [generar_forma(tipos.formas[nombre]) for nombre in sorted(tipos.formas)]
    usa = "\n".join(formas)
    importados = ["TypedDict", *(n for n in ("Literal", "NotRequired") if f"{n}[" in usa)]
    return f'''{ENCABEZADO}
"""Las formas de los parámetros y de las respuestas, como `TypedDict`.

Las de los parámetros (`<Grupo><Metodo>Params`) son cerradas: el editor completa los nombres y mypy o pyright marcan
un requerido que falta o una errata. Las de los esquemas son abiertas (`total=False`): describen lo que la API suele
mandar, pero una respuesta se lee con `.get()`, porque un campo puede faltar o llegar uno nuevo.
"""

from typing import {", ".join(sorted(importados))}


''' + "\n\n".join(formas)


def generar_grupos(raiz: Grupo, retornos: Mapping[str, str], tipos: Tipos) -> str:
    usados: set[str] = set()
    clases = [generar_grupo(g, retornos, usados, tipos) for g in sorted(todos_los_grupos(raiz), key=lambda g: g.clase)]
    clases.append(generar_grupos_del_cliente(raiz))
    importados = sorted(usados)
    linea = "from enrolamiento._generated.tipos import " + ", ".join(importados)
    if len(linea) <= ANCHO:
        import_de_tipos = linea + "\n"
    else:
        import_de_tipos = (
            "from enrolamiento._generated.tipos import (\n" + "".join(f"    {n},\n" for n in importados) + ")\n"
        )
    return f'''{ENCABEZADO}
"""Los grupos de operaciones del cliente, uno por `x-sdk-group` del contrato (guía 1).

Cada método recibe los parámetros del contrato como argumentos con nombre y `opciones` (las de la llamada), y devuelve
la respuesta decodificada: `dict` o `list` crudos, que se leen con `.get()`.
"""

from __future__ import annotations

from typing import Unpack, cast

from enrolamiento._generated.opciones import Ejecutor, OpcionesDeLlamada
from enrolamiento._generated.operaciones import OPERACIONES
{import_de_tipos}

''' + "\n\n".join(clases)


def propiedades_de_grupos(subgrupos: Mapping[str, Grupo]) -> str:
    return "".join(
        "\n    @property\n"
        f"    def {propiedad}(self) -> {grupo.clase}:\n"
        f'        """Las operaciones de `{grupo.acceso}`."""\n'
        f"        return self._grupo_{propiedad}\n"
        for propiedad, grupo in subgrupos.items()
    )


def generar_grupo(grupo: Grupo, retornos: Mapping[str, str], usados: set[str], tipos: Tipos) -> str:
    ranuras = Tupla(["_ejecutor", *(f"_grupo_{p}" for p in grupo.subgrupos)])
    crea = f"La crea el cliente: úsela desde él (`{grupo.acceso}`), no la cree usted."
    texto = f"class {grupo.clase}:\n"
    texto += docstring([f"Las operaciones de `{grupo.acceso}`.", "", *parrafo(crea, ANCHO - 4, ANCHO - 4)], "    ")
    texto += "\n" + literal(ranuras, "__slots__ = ", "", 1)
    texto += "\n    _ejecutor: Ejecutor\n"
    texto += "".join(f"    _grupo_{p}: {s.clase}\n" for p, s in grupo.subgrupos.items())
    texto += "\n    def __init__(self, ejecutor: Ejecutor) -> None:\n"
    texto += "        self._ejecutor = ejecutor\n"
    texto += "".join(f"        self._grupo_{p} = {s.clase}(ejecutor)\n" for p, s in grupo.subgrupos.items())
    texto += propiedades_de_grupos(grupo.subgrupos)
    for metodo in grupo.metodos.values():
        texto += "\n" + generar_metodo(metodo, retornos[metodo.op.id], usados, tipos)
    return texto


def doc_del_metodo(metodo: Metodo, forma: Forma) -> list[str]:
    op = metodo.op
    lineas = parrafo(op.resumen, ANCHO - 14, ANCHO - 8) if texto_de_doc(op.resumen) else [f"La operación `{op.id}`."]
    lineas.append("")
    if op.irreversible:
        irreversible = "**Irreversible.** No se puede deshacer: revise los parámetros antes de llamar."
        lineas += [*parrafo(irreversible, ANCHO - 8, ANCHO - 8), ""]
    lineas.append(f"Operación `{op.id}` del contrato.")
    if forma.campos:
        lineas += ["", "Parámetros:"]
    for campo in forma.campos:
        prefijo = f"    {campo.clave}{' (requerido)' if campo.requerido else ''}"
        if campo.descripcion is not None and texto_de_doc(campo.descripcion):
            cuerpo = parrafo(campo.descripcion, ANCHO - 10 - len(prefijo), ANCHO - 16, "        ")
            lineas += [f"{prefijo}: {cuerpo[0]}", *cuerpo[1:]]
        else:
            lineas.append(prefijo + ".")
    lanza = (
        "Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;"
        " ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos."
    )
    return [*lineas, "", *parrafo(lanza, ANCHO - 8, ANCHO - 8)]


def generar_metodo(metodo: Metodo, retorno: str, usados: set[str], tipos: Tipos) -> str:
    usados.add(metodo.params)
    usados.update(n for n in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", retorno, re.ASCII) if n in tipos.formas)
    texto = (
        f"    def {metodo.nombre}(\n"
        "        self,\n"
        "        *,\n"
        "        opciones: OpcionesDeLlamada | None = None,\n"
        f"        **params: Unpack[{metodo.params}],\n"
        f"    ) -> {retorno}:\n"
    )
    texto += docstring(doc_del_metodo(metodo, tipos.formas[metodo.params]), "        ")
    texto += literal(Crudo(f"OPERACIONES[{literal_de_texto(metodo.op.id)}]"), "operacion = ", "", 2)
    if retorno == "None":
        return texto + "        self._ejecutor.ejecutar(operacion, params, opciones)\n"
    texto += "        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)\n"
    return texto + f"        return cast({literal_de_texto(retorno)}, respuesta)\n"


def generar_grupos_del_cliente(raiz: Grupo) -> str:
    ranuras = Tupla([f"_grupo_{p}" for p in raiz.subgrupos])
    texto = "class GruposDelCliente:\n"
    texto += docstring(
        [
            "Los grupos del primer nivel de ClienteEnrolamiento, de solo lectura.",
            "",
            "ClienteEnrolamiento hereda de esta clase y llama a `GruposDelCliente.__init__` una vez, en su",
            "constructor.",
        ],
        "    ",
    )
    texto += "\n" + literal(ranuras, "__slots__ = ", "", 1) + "\n"
    texto += "".join(f"    _grupo_{p}: {g.clase}\n" for p, g in raiz.subgrupos.items())
    texto += "\n    def __init__(self, ejecutor: Ejecutor) -> None:\n"
    texto += "".join(f"        self._grupo_{p} = {g.clase}(ejecutor)\n" for p, g in raiz.subgrupos.items())
    return texto + propiedades_de_grupos(raiz.subgrupos)


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
