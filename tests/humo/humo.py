"""El humo: el SDK contra un servidor de verdad, por la red, con el transporte por omisión (`TransporteUrllib`).

Uso:
    python tests/humo/humo.py --prism http://127.0.0.1:4010   # una operación por grupo, contra Prism
    python tests/humo/humo.py --sandbox                       # certificaciones.v1.stats() contra el sandbox

- Contra Prism, sirviendo `contract/openapi.json` (`npx @stoplight/prism-cli mock`): una operación por grupo del
  cliente. Prism responde un 4xx si el pedido no cumple el contrato (y el SDK lanza); si lo cumple, responde el
  ejemplo 200 del contrato, que el humo compara con lo esperado. Pasar exige que el SDK arme un pedido válido y lea la
  respuesta.
- Contra el sandbox público (`URL_DEL_SANDBOX`): `certificaciones.v1.stats()` con credenciales de prueba, lo que hace
  un integrador sin cuenta. El sandbox es compartido (5 llamadas por segundo): hace una sola, y la CI lo corre solo
  de noche (`humo-sandbox.yml`).

Escribe una línea por operación y sale con 1 si alguna falla, con 2 si los argumentos no sirven. No usa nada fuera
del SDK y la biblioteca estándar: la CI lo corre con `python -I` sobre el wheel y el sdist instalados en un venv
limpio, fuera del repositorio.
"""

from __future__ import annotations

import sys
from collections.abc import Callable
from typing import TextIO

from enrolamiento import URL_DEL_SANDBOX, ClienteEnrolamiento, EnrolamientoError, Set

USO = "Uso: python tests/humo/humo.py --prism <url> | --sandbox"

# El RUT y el certificado de los ejemplos del contrato: Prism acepta cualquier valor con la forma correcta.
RUT = "11111111-1"
CONTRASENNA = "********"
DATA = "MIIC"


class SinLoEsperado(Exception):
    """La operación respondió, pero no lo que trae el ejemplo del contrato."""


def exigir(condicion: bool, que: str) -> None:
    if not condicion:
        raise SinLoEsperado(que)


def _caf(cliente: ClienteEnrolamiento) -> None:
    cafs = cliente.caf.listar(rut=RUT, tipoDocumento=33, Contrasenna=CONTRASENNA, Data=DATA)
    folios = [caf.get("FolioInicial") for caf in (cafs or {}).get("Cafs") or []]
    exigir(folios == [1101, 1001], f"FolioInicial {folios!r}, se esperaba [1101, 1001]")


def _certificaciones_v1(cliente: ClienteEnrolamiento) -> None:
    certificacion = cliente.certificaciones.v1.consultar(rut=RUT)
    direccion = (certificacion or {}).get("Direccion")
    exigir(direccion == "Calle Ejemplo 123, Santiago", f"Direccion {direccion!r}")


def _certificaciones_v2(cliente: ClienteEnrolamiento) -> None:
    iniciada = cliente.certificaciones.v2.iniciar(
        rut=RUT,
        Certificado={"Contrasenna": CONTRASENNA, "Data": DATA},
        Productos=[{"Nombre": "Licencia mensual", "Precio": 10000}],
        Servicios=[{"Nombre": "Implementación", "Precio": 100000}],
        Sets=[Set.SET_BASICO],
    )
    exigir(iniciada is True, f"respondió {iniciada!r}, se esperaba True")


def _certificados(cliente: ClienteEnrolamiento) -> None:
    valido = cliente.certificados.validar(rut=RUT, actualizar=True, Contrasenna=CONTRASENNA, Data=DATA)
    exigir(valido is True, f"respondió {valido!r}, se esperaba True")


def _empresas(cliente: ClienteEnrolamiento) -> None:
    empresa = cliente.empresas.datos(rut=RUT, representantes=True, Contrasenna=CONTRASENNA, Data=DATA)
    direccion = (empresa or {}).get("Direccion")
    exigir(direccion == "Calle Ejemplo 123, Santiago", f"Direccion {direccion!r}")


def _portabilidad(cliente: ClienteEnrolamiento) -> None:
    sesion = cliente.portabilidad.sesiones(
        rut=RUT,
        email="contacto@ejemplo.cl",
        prueba=False,
        referencia_externa="cliente-4821",
        url_retorno="https://erp.ejemplo.cl/portabilidad/volver",
    )
    identificador = (sesion or {}).get("id")
    exigir(identificador == "9b1e4c7a2d5f48e0b3a6c9d2e5f8a1b4", f"id {identificador!r}")


def _respaldos(cliente: ClienteEnrolamiento) -> None:
    lista = cliente.respaldos.listar(rut=RUT)
    respaldos = (lista or {}).get("respaldos") or []
    primero = respaldos[0].get("id") if respaldos else None
    exigir(primero == "3f9c2a7e5b1d4c08a6e2f0b9d7c41e53", f"id del primer respaldo {primero!r}")


def _estadisticas(cliente: ClienteEnrolamiento) -> None:
    stats = cliente.certificaciones.v1.stats()
    total = (stats or {}).get("Total")
    exigir(isinstance(total, int) and total > 0, f"Total {total!r}, se esperaba un entero mayor que 0")


CONTRA_PRISM: dict[str, Callable[[ClienteEnrolamiento], None]] = {
    "caf.listar": _caf,
    "certificaciones.v1.consultar": _certificaciones_v1,
    "certificaciones.v2.iniciar": _certificaciones_v2,
    "certificados.validar": _certificados,
    "empresas.datos": _empresas,
    "portabilidad.sesiones": _portabilidad,
    "respaldos.listar": _respaldos,
    "certificaciones.v1.stats": _estadisticas,
}
CONTRA_EL_SANDBOX: dict[str, Callable[[ClienteEnrolamiento], None]] = {
    "certificaciones.v1.stats": _estadisticas,
}


def correr(url_base: str, operaciones: dict[str, Callable[[ClienteEnrolamiento], None]], salida: TextIO) -> int:
    """Corre cada operación con un cliente nuevo; 0 si todas pasan, 1 si no."""
    fallas = 0
    for nombre, operacion in operaciones.items():
        # Lo que muestra el README en «Probar sin cuenta»: credenciales de prueba, homologación y sin reintentos (un
        # 4xx de Prism no se reintenta igual; así una falla no espera).
        cliente = ClienteEnrolamiento(
            url_base=url_base, usuario=RUT, apikey="cualquiera", ambiente=0, max_reintentos=0, timeout_ms=30000
        )
        problema: str | None = None
        try:
            operacion(cliente)
        except EnrolamientoError as error:
            problema = f"{type(error).__name__}: {error}"
        except SinLoEsperado as error:
            problema = f"respuesta inesperada: {error}"
        if problema is None:
            salida.write(f"ok     {nombre}\n")
        else:
            fallas += 1
            salida.write(f"FALLA  {nombre}: {problema}\n")
    salida.write(f"{len(operaciones) - fallas} de {len(operaciones)} operaciones respondieron lo esperado.\n")
    return 1 if fallas else 0


def main(argumentos: list[str], salida: TextIO = sys.stdout) -> int:
    if argumentos == ["--sandbox"]:
        return correr(URL_DEL_SANDBOX, CONTRA_EL_SANDBOX, salida)
    if len(argumentos) == 2 and argumentos[0] == "--prism" and argumentos[1].startswith(("http://", "https://")):
        return correr(argumentos[1], CONTRA_PRISM, salida)
    sys.stderr.write(USO + "\n")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
