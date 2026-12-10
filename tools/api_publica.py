"""La foto de la API pública (decisión 9 del spec): lo que un integrador puede usar, en texto, para compararla.

Uso:
    python tools/api_publica.py               # la escribe en la salida estándar
    python tools/api_publica.py --check       # sale con 1 si difiere de tests/api_publica.txt
    python tools/api_publica.py --actualizar  # reescribe tests/api_publica.txt

Lista lo exportado por `enrolamiento`, `enrolamiento.webhooks` y `enrolamiento.transporte` (su `__all__`): las
funciones con su firma; las clases con sus bases, su constructor, sus métodos, propiedades, constantes y atributos
públicos (también los de instancia que se asignan en un método, como los campos de los errores); los grupos del
cliente con sus métodos, y los parámetros de cada operación (los `TypedDict` de `**params`), con sus tipos y cuáles
son requeridos. No lista docstrings ni lo que empieza con `_`.

`tests/test_api_publica.py` compara la foto con `tests/api_publica.txt`: un cambio en la API pública aparece como
un diff en el pull request, que se revisa y se anota en el CHANGELOG. La foto no depende de la versión de Python
(3.11 a 3.15): los tipos se escriben con un formato propio, no con el `repr` de `typing`, que cambia entre versiones.
No lleva el valor de `VERSION` (cambia en cada versión) ni el de `VERSION_DEL_CONTRATO` (cambia con el contrato y no
es API): solo su tipo.

Sale con 2 si los argumentos no sirven.
"""

from __future__ import annotations

import ast
import inspect
import re
import sys
import textwrap
import types
import typing
from collections.abc import Callable, Iterator
from pathlib import Path

import enrolamiento
from enrolamiento import transporte, webhooks

RAIZ = Path(__file__).resolve().parent.parent
FOTO = RAIZ / "tests" / "api_publica.txt"
USO = "Uso: python tools/api_publica.py [--check | --actualizar]"

MODULOS: tuple[types.ModuleType, ...] = (enrolamiento, webhooks, transporte)
SIN_VALOR = frozenset({"VERSION", "VERSION_DEL_CONTRATO"})
ENCABEZADO = (
    "# La API pública del SDK: lo exportado por enrolamiento, enrolamiento.webhooks y enrolamiento.transporte.\n"
    "# Generado por tools/api_publica.py; no se edita a mano: `uv run python tools/api_publica.py --actualizar`.\n"
)


# --------------------------------------------------------------------------------------------------------------------
# Tipos y valores, en un formato que no cambia entre versiones de Python
# --------------------------------------------------------------------------------------------------------------------


def tipo(anotacion: object) -> str:  # noqa: PLR0911 — una rama por forma de anotación
    """Una anotación como se escribiría en el código: `str | None`, `Mapping[str, str]`, `Literal[0, 1]`."""
    if isinstance(anotacion, str):
        return anotacion
    if isinstance(anotacion, typing.ForwardRef):
        return anotacion.__forward_arg__
    if anotacion is None or anotacion is type(None):
        return "None"
    if anotacion is inspect.Parameter.empty:
        return ""
    if anotacion is typing.Any:
        return "Any"
    if anotacion is typing.Final:
        return "Final"
    origen = typing.get_origin(anotacion)
    argumentos = typing.get_args(anotacion)
    if origen is typing.Union or origen is types.UnionType:
        return " | ".join(tipo(a) for a in argumentos)
    if origen is typing.Literal:
        return "Literal[" + ", ".join(repr(a) for a in argumentos) + "]"
    if origen is not None:
        nombre = _nombre(anotacion) if origen in (typing.NotRequired, typing.Required) else _nombre(origen)
        return nombre + "[" + ", ".join(tipo(a) for a in argumentos) + "]"
    if isinstance(anotacion, type):
        return _nombre(anotacion)
    return repr(anotacion)


def _nombre(objeto: object) -> str:
    """El nombre corto de un tipo o de una forma especial de `typing` (`NotRequired`, `Required`)."""
    nombre = getattr(objeto, "__qualname__", None) or getattr(objeto, "_name", None) or getattr(objeto, "__name__", "")
    if not isinstance(nombre, str) or nombre == "":
        texto = repr(objeto)
        nombre = texto.removeprefix("typing.").split("[", 1)[0]
    return nombre


def valor(objeto: object) -> str:
    return repr(objeto)


def firma(funcion: Callable[..., object], *, sin_self: bool = False) -> str:
    """`(self, *, a: int = 1, **params: Unpack[X]) -> R`, con las anotaciones como texto."""
    sig = inspect.signature(funcion)
    partes: list[str] = []
    marca_de_solo_nombre = False
    parametros = list(sig.parameters.values())
    if sin_self and parametros and parametros[0].name in ("self", "cls"):
        parametros = parametros[1:]
    for i, p in enumerate(parametros):
        if p.kind is inspect.Parameter.KEYWORD_ONLY and not marca_de_solo_nombre:
            partes.append("*")
            marca_de_solo_nombre = True
        if p.kind is inspect.Parameter.VAR_POSITIONAL:
            marca_de_solo_nombre = True
        prefijo = "*" if p.kind is inspect.Parameter.VAR_POSITIONAL else ""
        if p.kind is inspect.Parameter.VAR_KEYWORD:
            prefijo = "**"
        texto = prefijo + p.name
        if p.annotation is not inspect.Parameter.empty:
            texto += ": " + tipo(p.annotation)
        if p.default is not inspect.Parameter.empty:
            texto += (" = " if p.annotation is not inspect.Parameter.empty else "=") + valor(p.default)
        partes.append(texto)
        siguiente = parametros[i + 1] if i + 1 < len(parametros) else None
        if p.kind is inspect.Parameter.POSITIONAL_ONLY and (
            siguiente is None or siguiente.kind is not inspect.Parameter.POSITIONAL_ONLY
        ):
            partes.append("/")
    retorno = "" if sig.return_annotation is inspect.Signature.empty else " -> " + tipo(sig.return_annotation)
    return "(" + ", ".join(partes) + ")" + retorno


# --------------------------------------------------------------------------------------------------------------------
# Clases
# --------------------------------------------------------------------------------------------------------------------


def _propias(clase: type) -> list[type]:
    """La clase y sus bases del SDK, de la más lejana a la más cercana (sin `object`, `Exception`, `Protocol`...)."""
    return [c for c in reversed(clase.__mro__) if c.__module__.split(".")[0] == "enrolamiento"]


_EXPORTADAS: frozenset[type] = frozenset(
    objeto
    for modulo in MODULOS
    for objeto in (getattr(modulo, nombre) for nombre in getattr(modulo, "__all__", []))
    if isinstance(objeto, type)
)


def _es_typeddict(clase: type) -> bool:
    return typing.is_typeddict(clase)


def _es_protocolo(clase: type) -> bool:
    return bool(getattr(clase, "_is_protocol", False))


def _atributos_de_instancia(clase: type) -> set[str]:
    """Los `self.<nombre> = ...` públicos de los métodos de la clase (sin heredar)."""
    nombres: set[str] = set()
    try:
        fuente = textwrap.dedent(inspect.getsource(clase))
    except (OSError, TypeError):
        return nombres
    for nodo in ast.walk(ast.parse(fuente)):
        objetivos: list[ast.expr] = []
        if isinstance(nodo, ast.Assign):
            objetivos = list(nodo.targets)
        elif isinstance(nodo, ast.AnnAssign):
            objetivos = [nodo.target]
        for objetivo in objetivos:
            if (
                isinstance(objetivo, ast.Attribute)
                and isinstance(objetivo.value, ast.Name)
                and objetivo.value.id == "self"
                and not objetivo.attr.startswith("_")
            ):
                nombres.add(objetivo.attr)
    return nombres


def _bases(clase: type) -> str:
    if _es_typeddict(clase):
        return "TypedDict, total=" + str(getattr(clase, "__total__", True))
    bases = [b for b in clase.__bases__ if b is not object]
    nombres = [_nombre(b) for b in bases]
    if _es_protocolo(clase) and "Protocol" not in nombres:
        nombres.append("Protocol")
    return ", ".join(nombres)


def describir_clase(clase: type, sangria: str = "") -> Iterator[str]:  # noqa: PLR0912 — una rama por clase de miembro
    """La clase y sus miembros públicos, uno por línea, ordenados por nombre."""
    if _es_typeddict(clase):
        yield from _describir_typeddict(clase, sangria)
        return
    bases = _bases(clase)
    yield f"{sangria}class {_nombre(clase)}" + (f"({bases})" if bases else "")
    adentro = sangria + "    "
    # Lo heredado de otra clase de la foto se lista allá; lo de una base que no se exporta (los grupos del cliente),
    # acá.
    propias = [c for c in _propias(clase) if c is clase or c not in _EXPORTADAS]
    constructores = [vars(c)["__init__"] for c in propias if "__init__" in vars(c)]
    if constructores and not _es_protocolo(clase):
        yield f"{adentro}__init__{firma(constructores[-1], sin_self=True)}"
    anotados: dict[str, str] = {}
    for c in propias:
        for nombre, anotacion in inspect.get_annotations(c).items():
            if not nombre.startswith("_"):
                anotados[nombre] = tipo(anotacion)
    miembros: dict[str, str] = {}
    for c in propias:
        for nombre, miembro in vars(c).items():
            if nombre.startswith("_"):
                continue
            if isinstance(miembro, property):
                retorno = typing.get_type_hints(miembro.fget).get("return") if miembro.fget is not None else None
                solo = "" if miembro.fset is None else ", se puede asignar"
                miembros[nombre] = f"{nombre}: {tipo(retorno)} (propiedad{solo})"
            elif isinstance(miembro, (classmethod, staticmethod)):
                # Desde la clase: el de clase ya viene ligado, sin `cls`.
                metodo: Callable[..., object] = getattr(clase, nombre)
                decorador = "classmethod" if isinstance(miembro, classmethod) else "staticmethod"
                miembros[nombre] = f"@{decorador} {nombre}{firma(metodo)}"
            elif inspect.isfunction(miembro):
                miembros[nombre] = f"{nombre}{firma(miembro, sin_self=True)}"
            elif isinstance(miembro, types.MemberDescriptorType):
                anotacion = anotados.get(nombre)
                miembros[nombre] = nombre if anotacion is None else f"{nombre}: {anotacion}"
            else:
                anotacion = anotados.get(nombre)
                cabeza = nombre if anotacion is None else f"{nombre}: {anotacion}"
                miembros[nombre] = cabeza if nombre in SIN_VALOR else f"{cabeza} = {valor(miembro)}"
    for nombre, anotacion in anotados.items():
        miembros.setdefault(nombre, f"{nombre}: {anotacion}")
    for c in propias:
        for nombre in _atributos_de_instancia(c):
            miembros.setdefault(nombre, f"{nombre} (atributo de instancia)")
    for nombre in sorted(miembros):
        yield adentro + miembros[nombre]


def _describir_typeddict(clase: type, sangria: str) -> Iterator[str]:
    yield f"{sangria}class {_nombre(clase)}({_bases(clase)})"
    requeridas: frozenset[str] = getattr(clase, "__required_keys__", frozenset())
    # El `__annotations__` de un TypedDict ya junta las claves de sus bases.
    anotaciones: dict[str, object] = dict(getattr(clase, "__annotations__", {}))
    for nombre in sorted(anotaciones):
        texto = tipo(anotaciones[nombre])
        for envoltura in ("NotRequired[", "Required["):
            if texto.startswith(envoltura):
                texto = texto[len(envoltura) : -1]
        yield f"{sangria}    {nombre}: {texto}" + (" (requerido)" if nombre in requeridas else "")


# --------------------------------------------------------------------------------------------------------------------
# Los grupos del cliente y los parámetros de sus operaciones
# --------------------------------------------------------------------------------------------------------------------


def _grupos(clase: type, ruta: str) -> Iterator[tuple[str, type]]:
    """Cada grupo alcanzable desde `clase` por sus propiedades, con su ruta (`cliente.certificaciones.v1`)."""
    for c in _propias(clase):
        for nombre, miembro in sorted(vars(c).items()):
            if nombre.startswith("_") or not isinstance(miembro, property) or miembro.fget is None:
                continue
            grupo = typing.get_type_hints(miembro.fget).get("return")
            if isinstance(grupo, type) and grupo.__module__ == "enrolamiento._generated.grupos":
                yield f"{ruta}.{nombre}", grupo
                yield from _grupos(grupo, f"{ruta}.{nombre}")


def _parametros_de(metodo: Callable[..., object]) -> type | None:
    """El `TypedDict` de `**params: Unpack[X]`, o `None`."""
    pistas = typing.get_type_hints(metodo, include_extras=True)
    for nombre, p in inspect.signature(metodo).parameters.items():
        if p.kind is inspect.Parameter.VAR_KEYWORD:
            argumentos = typing.get_args(pistas.get(nombre))
            if argumentos and isinstance(argumentos[0], type):
                return argumentos[0]
    return None


def describir_cliente() -> Iterator[str]:
    cliente = enrolamiento.ClienteEnrolamiento
    parametros: dict[str, type] = {}
    for ruta, grupo in _grupos(cliente, "cliente"):
        yield ""
        yield f"{ruta}  ({_nombre(grupo)})"
        for nombre, miembro in sorted(vars(grupo).items()):
            if nombre.startswith("_") or not inspect.isfunction(miembro):
                continue
            yield f"    {nombre}{firma(miembro, sin_self=True)}"
            forma = _parametros_de(miembro)
            if forma is not None:
                parametros[_nombre(forma)] = forma
    yield ""
    yield "== Los parámetros de las operaciones (`**params`) y las formas que usan"
    formas = _con_las_formas_que_usan(parametros)
    for nombre in sorted(formas):
        yield ""
        yield from describir_clase(formas[nombre])


_IDENTIFICADOR = re.compile(r"[A-Za-z_][A-Za-z0-9_]*", re.ASCII)


def _con_las_formas_que_usan(formas: dict[str, type]) -> dict[str, type]:
    """`formas` y los `TypedDict` de `enrolamiento._generated.tipos` que nombran sus claves, de forma transitiva
    (`Certificado` dentro de `CertificacionesV2IniciarParams`)."""
    from enrolamiento._generated import tipos  # noqa: PLC0415 — solo para resolver los nombres de las formas

    resultado = dict(formas)
    pendientes = list(formas.values())
    while pendientes:
        forma = pendientes.pop()
        for anotacion in dict(getattr(forma, "__annotations__", {})).values():
            for nombre in _IDENTIFICADOR.findall(tipo(anotacion)):
                candidata: object = getattr(tipos, nombre, None)
                if isinstance(candidata, type) and _es_typeddict(candidata) and nombre not in resultado:
                    resultado[nombre] = candidata
                    pendientes.append(candidata)
    return resultado


# --------------------------------------------------------------------------------------------------------------------
# Los módulos
# --------------------------------------------------------------------------------------------------------------------


def describir_modulo(modulo: types.ModuleType) -> Iterator[str]:
    yield f"== {modulo.__name__}"
    exportados: list[str] = list(getattr(modulo, "__all__", []))
    for nombre in sorted(exportados):
        objeto: object = getattr(modulo, nombre)
        yield ""
        if isinstance(objeto, types.ModuleType):
            yield f"{nombre}: módulo {objeto.__name__}"
        elif isinstance(objeto, type):
            yield from describir_clase(objeto)
        elif inspect.isfunction(objeto):
            yield f"def {nombre}{firma(objeto)}"
        else:
            cabeza = f"{nombre}: {_nombre(type(objeto))}"
            yield cabeza if nombre in SIN_VALOR else f"{cabeza} = {valor(objeto)}"


def foto() -> str:
    lineas: list[str] = [ENCABEZADO.rstrip("\n")]
    for modulo in MODULOS:
        lineas.append("")
        lineas.extend(describir_modulo(modulo))
    lineas.append("")
    lineas.append("== Los grupos del cliente")
    lineas.extend(describir_cliente())
    return "\n".join(lineas) + "\n"


def main(argumentos: list[str]) -> int:
    if len(argumentos) > 1 or (argumentos and argumentos[0] not in ("--check", "--actualizar")):
        print(USO, file=sys.stderr)
        return 2
    actual = foto()
    if not argumentos:
        sys.stdout.write(actual)
        return 0
    if argumentos[0] == "--actualizar":
        FOTO.write_text(actual, encoding="utf-8", newline="\n")
        print(f"Escrita {FOTO.relative_to(RAIZ).as_posix()}.")
        return 0
    commiteada = FOTO.read_text(encoding="utf-8") if FOTO.is_file() else ""
    if commiteada != actual:
        print(
            "La API pública cambió y tests/api_publica.txt no: revise el cambio, anótelo en el CHANGELOG y corra "
            "`uv run python tools/api_publica.py --actualizar`.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
