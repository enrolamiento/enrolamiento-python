# Generado por tools/generate.py desde contract/catalog.json. No editar.
"""Constantes con nombre para los valores de los enums del contrato (guía 4).

Son `int` o `str` comunes, no miembros de `enum.Enum`: sirven para escribir (`ambiente=Ambiente.HOMOLOGACION`), y lo
que llega de la API se devuelve tal cual, así que un valor nuevo nunca lanza.
"""

from typing import Final


class Ambiente:
    """Ambientes del SII.

    Los valores del enum `Ambiente` del contrato. La API los envía y los recibe como enteros, y puede sumar otros:
    compare con estas constantes sin suponer que la lista está completa. Son enteros comunes: lo que llega de la API se
    devuelve crudo, sin convertir.
    """

    __slots__ = ()

    HOMOLOGACION: Final = 0
    """Homologación."""
    PRODUCCION: Final = 1
    """Producción."""


class ClasificacionError:
    """Clasificaciones de los tipos de errores.

    Los valores del enum `ClasificacionError` del contrato. La API los envía y los recibe como enteros, y puede sumar
    otros: compare con estas constantes sin suponer que la lista está completa. Son enteros comunes: lo que llega de la
    API se devuelve crudo, sin convertir.
    """

    __slots__ = ()

    NINGUNO: Final = 0
    """No se encuentra en error."""
    SISTEMA: Final = 1
    """Error del sistema. Este debe resolverse en enrolamiento."""
    ADMIN: Final = 2
    """El usuario de la plataforma de enrolamiento puede resolver el problema."""
    CLIENTE: Final = 3
    """El cliente debe resolver la situación."""


class EstadoCertificacion:
    """Posible estados de la certificación.

    Los valores del enum `EstadoCertificacion` del contrato. La API los envía y los recibe como enteros, y puede sumar
    otros: compare con estas constantes sin suponer que la lista está completa. Son enteros comunes: lo que llega de la
    API se devuelve crudo, sin convertir.
    """

    __slots__ = ()

    CREADA: Final = 0
    """Creada, pero no comenzada aún."""
    EN_PROGRESO: Final = 1
    """En progreso."""
    COMPLETADA: Final = 2
    """Finalizada."""
    ERROR: Final = 3
    """Con error"""


class EtapaCertificacion:
    """Etapas por las que transita la certificación.

    Los valores del enum `EtapaCertificacion` del contrato. La API los envía y los recibe como enteros, y puede sumar
    otros: compare con estas constantes sin suponer que la lista está completa. Son enteros comunes: lo que llega de la
    API se devuelve crudo, sin convertir.
    """

    __slots__ = ()

    VERIFICACION_SII: Final = 0
    """En verificación del SII. Usualmente el representante legal puede tener situaciones pendientes en el SII."""
    INGRESO_DATOS: Final = 1
    """Ingreso de datos."""
    CONFIGURACION_SII: Final = 2
    """Proceso en el SII."""
    DECLARACION_FINAL: Final = 3
    """Declaración final."""
    COMPLETADA: Final = 4
    """Finalizada"""


class PasoCertificacion:
    """Pasos por los que transita la certificación en el SII.

    Los valores del enum `PasoCertificacion` del contrato. La API los envía y los recibe como enteros, y puede sumar
    otros: compare con estas constantes sin suponer que la lista está completa. Son enteros comunes: lo que llega de la
    API se devuelve crudo, sin convertir.
    """

    __slots__ = ()

    NINGUNO: Final = 0
    """Aún no comienza el proceso."""
    POSTULACION: Final = 1
    """Postulación."""
    PRUEBA: Final = 2
    """Set de prueba."""
    SIMULACION: Final = 3
    """Set de simulación."""
    INTERCAMBIO: Final = 4
    """Set de intercambio."""
    MUESTRAS_IMPRESAS: Final = 5
    """Muestras impresas."""


class ReiniciarProceso:
    """Procesos que se pueden reiniciar de la certificación.

    Los valores del enum `ReiniciarProceso` del contrato. La API los envía y los recibe como enteros, y puede sumar
    otros: compare con estas constantes sin suponer que la lista está completa. Son enteros comunes: lo que llega de la
    API se devuelve crudo, sin convertir.
    """

    __slots__ = ()

    CERTIFICACION: Final = 0
    """Reiniciar la certificación para que comience desde el set de prueba nuevamente."""
    MUESTRAS_IMPRESAS: Final = 1
    """Rehacer solo las muestras impresas y enviarlas al SII."""
    VERIFICACION_SII: Final = 2
    """Continuar la certificación que estaba en verificación SII."""


class Set:
    """Sets posibles a certificar.

    Los valores del enum `Set` del contrato. La API los envía y los recibe como enteros, y puede sumar otros: compare
    con estas constantes sin suponer que la lista está completa. Son enteros comunes: lo que llega de la API se devuelve
    crudo, sin convertir.
    """

    __slots__ = ()

    SET_BASICO: Final = 33
    """SET Básico (33, 56, 61)"""
    SET_EXENTO: Final = 34
    """SET Factura Exento (34, 56, 61)"""
    SET_BOLETA_AFECTA: Final = 39
    """SET Boleta Afecta (39, 61)"""
    SET_BOLETA_EXENTA: Final = 41
    """SET Boleta Exenta. (41, 61)"""
    SET_LIQUIDACION: Final = 43
    """Set Liquidación (43)"""
    SET_FACTURA_COMPRA: Final = 46
    """Set Factura Compra (46, 56, 61)"""
    SET_GUIA_DESPACHO: Final = 52
    """SET Guía de despacho (52)"""
    SET_EXPORTACION: Final = 110
    """SET Exportación (110, 111, 112)"""
