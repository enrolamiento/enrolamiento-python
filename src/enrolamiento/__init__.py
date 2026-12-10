"""SDK oficial de Python para la API de Enrolamiento.

```python
from enrolamiento import ClienteEnrolamiento, ErrorDeApi

cliente = ClienteEnrolamiento(ambiente=0)  # usuario y apikey desde ENROLAMIENTO_USUARIO y ENROLAMIENTO_APIKEY
try:
    caf = cliente.caf.descargar(rut="76123456-7", tipoDocumento=33, cantidad=10)
except ErrorDeApi as e:
    print(e.codigo, e.mensaje)
```

Los webhooks se verifican con `enrolamiento.webhooks`; otro cliente HTTP se usa con `enrolamiento.transporte`.
"""

from enrolamiento import transporte, webhooks
from enrolamiento._cliente import ClienteEnrolamiento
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
from enrolamiento._generated.enums import (
    Ambiente,
    ClasificacionError,
    EstadoCertificacion,
    EtapaCertificacion,
    PasoCertificacion,
    ReiniciarProceso,
    Set,
)
from enrolamiento._generated.opciones import OpcionesDeLlamada
from enrolamiento._generated.operaciones import VERSION_DEL_CONTRATO
from enrolamiento._version import VERSION

URL_DEL_SANDBOX = ClienteEnrolamiento.URL_DEL_SANDBOX
"""La URL del sandbox (guía 9); la misma que `ClienteEnrolamiento.URL_DEL_SANDBOX`."""

__all__ = [
    "URL_DEL_SANDBOX",
    "VERSION",
    "VERSION_DEL_CONTRATO",
    "Ambiente",
    "ClasificacionError",
    "ClienteEnrolamiento",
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
    "EstadoCertificacion",
    "EtapaCertificacion",
    "OpcionesDeLlamada",
    "PasoCertificacion",
    "ReiniciarProceso",
    "Set",
    "transporte",
    "webhooks",
]
