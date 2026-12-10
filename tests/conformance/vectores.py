"""Lee los vectores de `sdk-conformance` desde la carpeta de la variable `ENROLAMIENTO_VECTORES` (README de
sdk-conformance, «Cómo se leen los vectores»).

Entiende los formatos de `vectors-v4`: el 1 de `webhooks.json` y `ambiente.json`, el 2 de `errores.json`
(`cuerpoBase64`), el 2 de `parametros.json` (`opcionesDelCliente` y `opcionesDeLlamada` con `cabeceras`,
`queryCodificada`, `userAgentDelIntegrador`), el 3 de `reintentos.json` (`cuerpoBase64`, `datos`, `sinDatos`) y el
corpus de UTF-8. Los formatos anteriores de esos archivos no: un ejecutor de v4 corre los vectores de v4.

Rechaza una `version` que no conoce y toda clave que no conoce: un ejecutor que ignorara `cuerpoBase64` correría el
caso con el cuerpo vacío y pasaría sin probar nada.

Sin la variable, o con la carpeta vacía, lanza `VectoresInvalidos`: las pruebas de conformidad fallan, nunca se
saltan.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal, cast

from enrolamiento._nucleo.operacion import Operacion, Parametro, Reintentable
from enrolamiento._nucleo.utf8 import es_objeto

__all__ = [
    "Caso",
    "CasoDelCorpus",
    "VectoresInvalidos",
    "cabeceras",
    "cargar",
    "carpeta",
    "casos_de",
    "casos_del_corpus",
    "corpus",
    "cuerpo",
    "operaciones",
]

VARIABLE: Final = "ENROLAMIENTO_VECTORES"

VERSIONES_CONOCIDAS: Final[Mapping[str, tuple[int, ...]]] = {
    "webhooks": (1,),
    "ambiente": (1,),
    "parametros": (2,),
    "errores": (2,),
    "reintentos": (3,),
}
VERSIONES_DEL_CORPUS: Final = (1,)

_LLAMADA: Final = ("operacion", "metodo", "params")

_CATALOGO: Final = Path(__file__).resolve().parents[2] / "contract" / "catalog.json"


class VectoresInvalidos(Exception):
    """Faltan los vectores o un archivo trae algo que este ejecutor no conoce."""


@dataclass(frozen=True, slots=True)
class Caso:
    nombre: str
    entrada: dict[str, object]
    esperado: dict[str, object]


@dataclass(frozen=True, slots=True)
class CasoDelCorpus:
    id: int
    tipo: str
    bytes: bytes
    esperado: list[int]


def carpeta() -> Path:
    """La carpeta de los vectores. Falla si la variable falta, está vacía, o la carpeta no trae ningún `.json`."""
    valor = os.environ.get(VARIABLE, "")
    if valor == "":
        raise VectoresInvalidos(
            f"Falta la variable {VARIABLE}: defínala con la carpeta vectors de sdk-conformance, por ejemplo "
            f"«{VARIABLE}=$PWD/../sdk-conformance/vectors pytest». Las pruebas de conformidad no se saltan."
        )
    ruta = Path(valor)
    if not ruta.is_dir() or not any(ruta.glob("*.json")):
        raise VectoresInvalidos(f"{ruta} no es una carpeta con vectores: revise {VARIABLE}.")
    return ruta


def _leer(nombre: str) -> object:
    ruta = carpeta() / nombre
    if not ruta.is_file():
        raise VectoresInvalidos(f"No existe {ruta}: revise que {VARIABLE} apunte a la carpeta vectors.")
    return json.loads(ruta.read_text(encoding="utf-8"))


def cargar(archivo: str) -> list[Caso]:
    """Los casos de `archivo` (`errores`, `reintentos`, ...), en el orden del archivo."""
    archivo = archivo.removesuffix(".json")
    return casos_de(archivo, _leer(archivo + ".json"))


def casos_de(archivo: str, contenido: object) -> list[Caso]:
    """Comprueba el contenido de un archivo de casos ya leído y devuelve sus casos."""
    if archivo not in VERSIONES_CONOCIDAS:
        raise VectoresInvalidos(f"{archivo}.json: este ejecutor no conoce ese archivo.")
    conocidas = VERSIONES_CONOCIDAS[archivo]
    donde = archivo + ".json"
    datos = _claves(donde, contenido, ("version", "casos"))
    version = datos["version"]
    if not isinstance(version, int) or isinstance(version, bool) or version not in conocidas:
        raise VectoresInvalidos(
            f"{donde}: formato {json.dumps(version)}; este ejecutor entiende {conocidas}. Actualice el ejecutor o "
            "fije los vectores a una etiqueta que entienda."
        )
    lista = datos["casos"]
    if not isinstance(lista, list) or not lista:
        raise VectoresInvalidos(f"{donde}: «casos» no es una lista con al menos un caso.")
    casos = [_caso(archivo, caso, i) for i, caso in enumerate(cast("list[object]", lista))]
    nombres = [c.nombre for c in casos]
    if len(set(nombres)) != len(nombres):
        raise VectoresInvalidos(f"{donde}: hay casos con el mismo nombre.")
    return casos


def corpus() -> list[CasoDelCorpus]:
    """Los casos de `utf8-corpus.json`, con los bytes ya decodificados del base64."""
    return casos_del_corpus(_leer("utf8-corpus.json"))


def casos_del_corpus(contenido: object) -> list[CasoDelCorpus]:
    donde = "utf8-corpus.json"
    datos = _claves(donde, contenido, ("version", "semilla", "casos"))
    if type(datos["version"]) is not int or datos["version"] not in VERSIONES_DEL_CORPUS:
        raise VectoresInvalidos(f"{donde}: formato {json.dumps(datos['version'])}; este ejecutor entiende el 1.")
    lista = datos["casos"]
    if not isinstance(lista, list) or not lista:
        raise VectoresInvalidos(f"{donde}: «casos» no es una lista con al menos un caso.")
    casos: list[CasoDelCorpus] = []
    for i, crudo in enumerate(cast("list[object]", lista)):
        aqui = f"{donde}, caso #{i + 1}"
        caso = _claves(aqui, crudo, ("id", "tipo", "bytesBase64", "esperado"))
        ident, tipo, esperado = caso["id"], caso["tipo"], caso["esperado"]
        if not isinstance(ident, int) or not isinstance(tipo, str) or not isinstance(esperado, list):
            raise VectoresInvalidos(f"{aqui}: «id», «tipo» o «esperado» no tienen su tipo.")
        puntos: list[int] = []
        for punto in cast("list[object]", esperado):
            if not isinstance(punto, int) or isinstance(punto, bool):
                raise VectoresInvalidos(f"{aqui}: «esperado» no es una lista de code points.")
            puntos.append(punto)
        casos.append(
            CasoDelCorpus(
                id=ident, tipo=tipo, bytes=_base64(aqui + ", bytesBase64", caso["bytesBase64"]), esperado=puntos
            )
        )
    return casos


def cuerpo(respuesta: Mapping[str, object]) -> bytes:
    """Los bytes de una respuesta simulada ya comprobada: `cuerpoBase64`, o `cuerpo` en UTF-8, o vacío."""
    if "cuerpoBase64" in respuesta:
        return _base64("cuerpoBase64", respuesta["cuerpoBase64"])
    texto = respuesta.get("cuerpo", "")
    if not isinstance(texto, str):
        raise VectoresInvalidos("«cuerpo» no es un texto.")
    return texto.encode("utf-8")


def cabeceras(respuesta: Mapping[str, object]) -> dict[str, str]:
    """Las cabeceras de una respuesta simulada (puede no traerlas)."""
    crudas = respuesta.get("cabeceras", {})
    if not isinstance(crudas, dict):
        raise VectoresInvalidos("«cabeceras» no es un objeto.")
    resultado: dict[str, str] = {}
    for nombre, valor in cast("dict[object, object]", crudas).items():
        if not isinstance(nombre, str) or not isinstance(valor, str):
            raise VectoresInvalidos("«cabeceras» trae un valor que no es texto.")
        resultado[nombre] = valor
    return resultado


def operaciones() -> dict[str, Operacion]:
    """Las operaciones del catálogo del repo (`contract/catalog.json`), por `operationId`."""
    if not _CATALOGO.is_file():
        raise VectoresInvalidos(f"No existe {_CATALOGO}: el catálogo del contrato tiene que estar en el repo.")
    datos = cast("dict[str, object]", json.loads(_CATALOGO.read_text(encoding="utf-8")))
    resultado: dict[str, Operacion] = {}
    for crudo in cast("list[dict[str, object]]", datos["operaciones"]):
        op = _operacion(crudo)
        resultado[op.id] = op
    return resultado


def _operacion(o: dict[str, object]) -> Operacion:
    def textos(clave: str) -> tuple[str, ...]:
        return tuple(cast("list[str]", o[clave]))

    reintentable = cast("dict[str, list[str]]", o["reintentable"])
    parametros = cast("dict[str, dict[str, object]]", o["parametros"])
    return Operacion(
        id=cast("str", o["id"]),
        grupo=textos("grupo"),
        nombre=cast("str", o["nombre"]),
        metodo=cast("str", o["metodo"]),
        ruta=cast("str", o["ruta"]),
        en_ruta=textos("enRuta"),
        en_query=textos("enQuery"),
        en_cabecera=cast("dict[str, str]", o["enCabecera"]),
        en_cuerpo=textos("enCuerpo"),
        cuerpo=cast("Literal['plano', 'ninguno']", o["cuerpo"]),
        idempotente=o["idempotente"] is True,
        irreversible=o["irreversible"] is True,
        ambiente=cast("Literal['query', 'ruta', 'no']", o["ambiente"]),
        ambiente_obligatorio=o["ambienteObligatorio"] is True,
        query_fija=cast("dict[str, str]", o.get("queryFija", {})),
        reintentable=Reintentable(
            automatico=tuple(reintentable["automatico"]),
            manual=tuple(reintentable["manual"]),
            nunca=tuple(reintentable["nunca"]),
        ),
        parametros={
            nombre: Parametro(requerido=p["requerido"] is True, tipo=cast("dict[str, object]", p["tipo"]))
            for nombre, p in parametros.items()
        },
    )


def _caso(archivo: str, crudo: object, indice: int) -> Caso:  # noqa: PLR0912 — una rama por archivo
    nombre_crudo = crudo.get("nombre") if es_objeto(crudo) else None
    nombre = nombre_crudo if isinstance(nombre_crudo, str) else f"#{indice + 1}"
    donde = f"{archivo}.json, caso «{nombre}»"
    caso = _claves(donde, crudo, ("nombre", "entrada", "esperado"))
    if not isinstance(caso["nombre"], str):
        raise VectoresInvalidos(f"{donde}: «nombre» no es un texto.")
    esperado_crudo = caso["esperado"]
    esperado_dict = esperado_crudo if es_objeto(esperado_crudo) else {}
    if archivo == "webhooks":
        entrada = _claves(
            f"{donde}, entrada", caso["entrada"], ("cuerpoBase64", "cabeceras", "secreto", "ahora"), ("toleranciaMs",)
        )
        valido = esperado_dict.get("valido") is True
        esperado = _claves(
            f"{donde}, esperado", esperado_crudo, ("valido", "evento") if valido else ("valido", "error")
        )
    elif archivo in ("ambiente", "parametros"):
        v2 = archivo == "parametros"
        entrada = _claves(
            f"{donde}, entrada",
            caso["entrada"],
            (*_LLAMADA, "ambienteDelCliente"),
            ("opcionesDelCliente", "opcionesDeLlamada") if v2 else (),
        )
        for clave in ("opcionesDelCliente", "opcionesDeLlamada"):
            if clave in entrada:
                _opciones_con_cabeceras(f"{donde}, {clave}", entrada[clave])
        if esperado_dict.get("envia") is True:
            esperado = _claves(
                f"{donde}, esperado",
                esperado_crudo,
                ("envia", "metodoHttp", "ruta", "query", "cuerpo"),
                ("cabeceras", "queryCodificada", "userAgentDelIntegrador") if v2 else ("cabeceras",),
            )
        else:
            esperado = _claves(f"{donde}, esperado", esperado_crudo, ("envia", "error"), ("sugerencia",))
    elif archivo == "errores":
        entrada = _claves(f"{donde}, entrada", caso["entrada"], (*_LLAMADA, "respuesta"))
        _respuesta(f"{donde}, respuesta", entrada["respuesta"])
        esperado = _claves(
            f"{donde}, esperado",
            esperado_crudo,
            (
                "clase",
                "jerarquia",
                "status",
                "codigo",
                "subcodigo",
                "mensaje",
                "reintentable",
                "operacion",
                "urlDeAyuda",
            ),
        )
    else:
        entrada = _claves(f"{donde}, entrada", caso["entrada"], (*_LLAMADA, "respuestas"), ("opcionesDelCliente",))
        respuestas = entrada["respuestas"]
        if not isinstance(respuestas, list) or not respuestas:
            raise VectoresInvalidos(f"{donde}: «respuestas» no es una lista con al menos una.")
        for i, respuesta in enumerate(cast("list[object]", respuestas)):
            _respuesta(f"{donde}, respuesta {i + 1}", respuesta)
        if "opcionesDelCliente" in entrada:
            _claves(
                f"{donde}, opcionesDelCliente",
                entrada["opcionesDelCliente"],
                (),
                ("maxReintentos", "esperaMaximaMs", "timeoutMs"),
            )
        esperado = _claves(f"{donde}, esperado", esperado_crudo, ("intentos",), ("lanza", "datos", "sinDatos"))
        if sum(clave in esperado for clave in ("lanza", "datos", "sinDatos")) > 1:
            raise VectoresInvalidos(f"{donde}: «lanza», «datos» y «sinDatos» se excluyen entre sí.")
        if "sinDatos" in esperado and esperado["sinDatos"] is not True:
            raise VectoresInvalidos(f"{donde}: «sinDatos» tiene que ser true.")
    return Caso(nombre=caso["nombre"], entrada=entrada, esperado=esperado)


def _opciones_con_cabeceras(donde: str, crudo: object) -> None:
    """`{"cabeceras": {nombre: texto o null}}`, y nada más (formato 2 de `parametros.json`)."""
    opciones = _claves(donde, crudo, ("cabeceras",))
    cabeceras_crudas = opciones["cabeceras"]
    if not es_objeto(cabeceras_crudas) or not all(
        valor is None or isinstance(valor, str) for valor in cabeceras_crudas.values()
    ):
        raise VectoresInvalidos(f"{donde}: «cabeceras» no es un objeto de nombre a texto o null.")


def _respuesta(donde: str, crudo: object) -> None:
    """`{"red": true}`, o `status` con `cabeceras` opcionales y el cuerpo: `cuerpo` o `cuerpoBase64`, exactamente
    uno (desde el formato 2 de `errores.json` y `reintentos.json`)."""
    if es_objeto(crudo) and "red" in crudo:
        respuesta = _claves(donde, crudo, ("red",))
        if respuesta["red"] is not True:
            raise VectoresInvalidos(f"{donde}: «red» tiene que ser true.")
        return
    respuesta = _claves(donde, crudo, ("status",), ("cabeceras", "cuerpo", "cuerpoBase64"))
    if ("cuerpo" in respuesta) == ("cuerpoBase64" in respuesta):
        raise VectoresInvalidos(f"{donde}: una respuesta trae «cuerpo» o «cuerpoBase64», exactamente uno.")
    if "cuerpoBase64" in respuesta:
        _base64(f"{donde}, cuerpoBase64", respuesta["cuerpoBase64"])


def _claves(
    donde: str, objeto: object, obligatorias: tuple[str, ...], opcionales: tuple[str, ...] = ()
) -> dict[str, object]:
    """`objeto` si es un objeto JSON con todas las `obligatorias` y ninguna clave fuera de ellas y las `opcionales`."""
    if not es_objeto(objeto):
        raise VectoresInvalidos(f"{donde}: no es un objeto.")
    resultado = objeto
    faltan = [clave for clave in obligatorias if clave not in resultado]
    if faltan:
        raise VectoresInvalidos(f"{donde}: faltan claves: {', '.join(faltan)}.")
    desconocidas = [clave for clave in resultado if clave not in obligatorias and clave not in opcionales]
    if desconocidas:
        raise VectoresInvalidos(f"{donde}: claves desconocidas: {', '.join(desconocidas)}.")
    return resultado


def _base64(donde: str, valor: object) -> bytes:
    """Los bytes de `valor` si es base64 canónico (el que volvería a dar codificarlos)."""
    if not isinstance(valor, str):
        raise VectoresInvalidos(f"{donde}: no es base64 canónico.")
    try:
        datos = base64.b64decode(valor, validate=True)
    except (binascii.Error, ValueError):
        datos = None
    if datos is None or base64.b64encode(datos).decode("ascii") != valor:
        raise VectoresInvalidos(f"{donde}: no es base64 canónico.")
    return datos
