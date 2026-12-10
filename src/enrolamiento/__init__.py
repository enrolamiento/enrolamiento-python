"""SDK oficial de Python para la API de Enrolamiento."""

from enrolamiento._errores import (
    EnrolamientoError,
    ErrorDeApi,
    ErrorDeAutenticacion,
    ErrorDeConexion,
    ErrorDeConfiguracion,
    ErrorDeFirma,
    ErrorDeFramework,
    ErrorDeLimite,
    ErrorDeNegocio,
    ErrorDeTiempoAgotado,
)
from enrolamiento._version import VERSION

__all__ = [
    "VERSION",
    "EnrolamientoError",
    "ErrorDeApi",
    "ErrorDeAutenticacion",
    "ErrorDeConexion",
    "ErrorDeConfiguracion",
    "ErrorDeFirma",
    "ErrorDeFramework",
    "ErrorDeLimite",
    "ErrorDeNegocio",
    "ErrorDeTiempoAgotado",
]
