# Generado por tools/generate.py desde contract/catalog.json. No editar.
"""Las formas de los parámetros y de las respuestas, como `TypedDict`.

Las de los parámetros (`<Grupo><Metodo>Params`) son cerradas: el editor completa los nombres y mypy o pyright marcan
un requerido que falta o una errata. Las de los esquemas son abiertas (`total=False`): describen lo que la API suele
mandar, pero una respuesta se lee con `.get()`, porque un campo puede faltar o llegar uno nuevo.
"""

from typing import Literal, NotRequired, TypedDict


class Acteco(TypedDict, total=False):
    """Datos de la actividad economica."""

    AffectoIva: str | None
    """Si es afecto a iva o no la actividad. (SI|NO)"""
    Codigo: str | None
    """Codigo de la actividad en el SII."""
    Nombre: str | None
    """Nombre de la actividad."""


class ActualizarCertificacion(TypedDict, total=False):
    """Datos de la certificación para actualizar. (Solo se actualizan los campos que no vengan nulos)"""

    Certificado: "Certificado | None"
    """Actualizar los datos del certificado. (v2+)"""
    Direccion: str | None
    """Direccion"""
    DireccionRegional: str | None
    """Direccion regional"""
    Giro: str | None
    """Giro comercial"""
    Productos: "list[Producto] | None"
    """Listado de productos. (nombre;precio)"""
    RazonSocial: str | None
    """Razon social"""
    Referencia: str | None
    """Referencia"""
    Servicios: "list[Servicio] | None"
    """Listado de servicios. (nombre;precio)"""
    Sets: list[int] | None
    """Sets a certificar."""


class AnulacionMasivaRestultadoAnular(TypedDict, total=False):
    """Resultado de la anulación masiva de folios."""

    Anulados: int
    """Cantidad de folios anulados"""


class CafAnulacionMasivaAnularParams(TypedDict):
    """Los parámetros de `cliente.caf.anulacion_masiva_anular()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Es **irreversible** en los dos ambientes: con `ambiente=0` anula en el SII de
    certificación. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en producción, el
    default. Un número distinto de 0 y 1 no da error y corre en homologación. En caf_v1_reobtener, ese mismo número
    corre en producción: use 0 o 1 en las dos.
    """
    consultar_sii: NotRequired[str]
    """Con `forzar` (sin distinguir mayúsculas) la API no contesta de memoria un rechazo del SII: le vuelve a
    preguntar, y lo que conteste reemplaza lo recordado. Se atiende uno por minuto para la misma combinación de usuario
    de la API, ambiente, RUT, tipo de documento y operación (`descargar` y la anulación masiva cuentan por separado); el
    siguiente dentro del minuto usa la memoria. Solo tiene efecto con la memoria de rechazos activa para el cliente (ver
    `X-Respuesta-De-Memoria`).
    """
    folioFinal: int
    """Folio final del CAF"""
    folioInicial: int
    """Folio inicial del CAF"""
    mensaje: NotRequired[str]
    """Mensaje de annulacion. (por defecto: ANTIGUOS)"""
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE."""


class CafAnulacionMasivaListarParams(TypedDict):
    """Los parámetros de `cliente.caf.anulacion_masiva_listar()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación. En caf_v1_reobtener, ese
    mismo número corre en producción: use 0 o 1 en las dos.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE."""


class CafAnuladosParams(TypedDict):
    """Los parámetros de `cliente.caf.anulados()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE."""


class CafAnularParams(TypedDict):
    """Los parámetros de `cliente.caf.anular()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 tampoco da error y también corre en producción.
    """
    cafFinal: NotRequired[int]
    """Opcional; se envía junto con `cafInicial`. Folio final del CAF que contiene el rango a anular: el `FolioFinal`
    de ese CAF en caf_v1_listar. Las mismas reglas que `cafInicial`.
    """
    cafInicial: NotRequired[int]
    """Opcional; se envía junto con `cafFinal`. Folio inicial del CAF que contiene el rango a anular: el
    `FolioInicial` de ese CAF en caf_v1_listar. Si no se envía ninguno de los dos, el CAF que se le declara al SII es el
    mismo rango a anular (`inicio` a `fin`), como siempre. Si se envía uno solo, si viene repetido, si no es un entero
    mayor o igual a 1 (`abc`, vacío, `1.5`, `0`) o si el rango a anular no cabe en el CAF, responde
    `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado ni el SII.
    """
    fin: int
    """Último folio a anular, incluido. Con `cafInicial` y `cafFinal`, no puede ser mayor que `cafFinal`."""
    inicio: int
    """Primer folio a anular. Con `cafInicial` y `cafFinal`, no puede ser menor que `cafInicial` ni mayor que `fin`."""
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE."""


class CafAutorizado(TypedDict, total=False):
    """Un CAF autorizado por el SII para la empresa y el tipo, segun el listado de reobtencion."""

    Cantidad: int
    """Folios del CAF, con los dos extremos incluidos: FolioFinal - FolioInicial + 1. Es de solo lectura: la calcula
    la API.
    """
    FechaAutorizacion: str | None
    """Fecha de autorizacion del CAF (yyyy-MM-dd)."""
    FolioFinal: int
    """Ultimo folio del CAF, incluido."""
    FolioInicial: int
    """Primer folio del CAF."""


class CafConsultaParams(TypedDict):
    """Los parámetros de `cliente.caf.consulta()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación.
    """
    mesesVentana: NotRequired[int]
    """Meses hacia atrás a buscar la última emisión, de 1 a 60. Sin él, la consulta mira los últimos 6 meses como
    siempre. Con él, y si el cliente tiene habilitada la ventana extendida, la búsqueda se ancla en los CAF autorizados
    y la respuesta trae los campos adicionales; si no la tiene habilitada, se ignora y la respuesta no trae
    `MesesVentanaEfectiva`. Un valor fuera de 1 a 60 da `PARAMETRO_FUERA_DE_RANGO`, esté o no habilitada.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE."""


class CafDescargarParams(TypedDict):
    """Los parámetros de `cliente.caf.descargar()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 tampoco da error y también corre en producción.
    """
    cantidad: int
    """Cantidad de folios a descargar."""
    consultar_sii: NotRequired[str]
    """Con `forzar` (sin distinguir mayúsculas) la API no contesta de memoria un rechazo del SII: le vuelve a
    preguntar, y lo que conteste reemplaza lo recordado. Se atiende uno por minuto para la misma combinación de usuario
    de la API, ambiente, RUT, tipo de documento y operación (`descargar` y la anulación masiva cuentan por separado); el
    siguiente dentro del minuto usa la memoria. Solo tiene efecto con la memoria de rechazos activa para el cliente (ver
    `X-Respuesta-De-Memoria`). Nunca salta la entrega de un CAF ya timbrado (el replay de un OK).
    """
    descargarCafAntiguos: NotRequired[bool]
    """Si se desea descargar CAF con más de 3 meses de antigüedad. Por omisión solo se devuelven CAF recientes."""
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE."""
    ultimoFolio: NotRequired[int]
    """Último folio generado por el SII. (El sistema devolverá un CAF que comience mínimo en {ultimoFolio}+1)"""


class CafDetalleFoliosParams(TypedDict):
    """Los parámetros de `cliente.caf.detalle_folios()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación. En caf_v1_reobtener, ese
    mismo número corre en producción: use 0 o 1.
    """
    folioFinal: int
    """Último folio del rango, incluido: un entero mayor o igual a 1, no menor que `folioInicial`. Un valor menor que
    1, o menor que `folioInicial`, responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado ni el SII.
    """
    folioInicial: int
    """Primer folio del rango: un entero mayor o igual a 1, no mayor que `folioFinal`. Puede caer en cualquier CAF,
    entre dos CAF o fuera de todos. Un valor menor que 1, o mayor que `folioFinal`, responde `PARAMETRO_FUERA_DE_RANGO`
    sin tocar el certificado ni el SII.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39 y 41 boletas, 56 nota de
    débito, 61 nota de crédito, entre otros. Todos se admiten, en los dos ambientes. En boletas el tope por consulta es
    de 50.000 folios: consulte CAF por CAF.
    """


class CafDetalleFoliosTodosParams(TypedDict):
    """Los parámetros de `cliente.caf.detalle_folios_todos()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación. En caf_v1_reobtener, ese
    mismo número corre en producción: use 0 o 1.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39 y 41 boletas, 56 nota de
    débito, 61 nota de crédito, entre otros. Todos se admiten, en los dos ambientes. En boletas el tope por consulta es
    de 50.000 folios: consulte CAF por CAF.
    """


class CafEstadoFoliosParams(TypedDict):
    """Los parámetros de `cliente.caf.estado_folios()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación. En caf_v1_reobtener, ese
    mismo número corre en producción: use 0 o 1 en las dos.
    """
    folioFinal: int
    """Último folio del rango, incluido: un entero mayor o igual a 1, no menor que `folioInicial`, y del mismo CAF de
    caf_v1_listar. Un valor menor que 1, o menor que `folioInicial`, responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el
    certificado ni el SII.
    """
    folioInicial: int
    """Primer folio del rango: un entero mayor o igual a 1, no mayor que `folioFinal`. Tome el `FolioInicial` de un
    CAF de caf_v1_listar, o un folio dentro de ese CAF. Un valor menor que 1, o mayor que `folioFinal`, responde
    `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado ni el SII.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39 y 41 boletas, 56 nota de
    débito, 61 nota de crédito, entre otros. 39 y 41 solo en certificación (`ambiente=0`).
    """


class CafListarParams(TypedDict):
    """Los parámetros de `cliente.caf.listar()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación. En caf_v1_reobtener, ese
    mismo número corre en producción: use 0 o 1 en las dos.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39 y 41 boletas, 56 nota de
    débito, 61 nota de crédito, entre otros.
    """


class CafOlvidarMemoriaParams(TypedDict):
    """Los parámetros de `cliente.caf.olvidar_memoria()`."""

    rut: str
    """RUT de la empresa."""


class CafReobtenerParams(TypedDict):
    """Los parámetros de `cliente.caf.reobtener()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 tampoco da error y también corre en producción. En caf_v1_listar
    y caf_v1_estado_folios, en cambio, ese mismo número corre en homologación: use 0 o 1.
    """
    descargarCafAntiguos: NotRequired[bool]
    """Si se desea descargar CAF con más de 3 meses de antigüedad. Por omisión solo se devuelven CAF recientes. Sin
    `folioInicial`, la API recorre los CAF de la primera página del listado de reobtención del SII, del más nuevo al más
    antiguo: si ninguno tiene menos de 3 meses (por la fecha con que el SII lo lista), la respuesta es
    `UNKNOWN_ERROR_CAF` con «Error desconocido descargando el CAF.»: repita con `descargarCafAntiguos=true` o pida el
    CAF con `folioInicial`. Con `folioInicial` este parámetro no se usa.
    """
    folioInicial: NotRequired[int]
    """Opcional. Folio inicial del CAF a reobtener: un número entero mayor o igual a 1, el `FolioInicial` de un CAF
    de caf_v1_listar. Sin él se reobtiene el último CAF, como siempre. Con él se reobtiene el CAF que empieza en ese
    folio, sin el filtro de 3 meses de `descargarCafAntiguos`, que no se usa. El CAF se busca solo en la primera página
    del listado de reobtención del SII, que no es la fuente de caf_v1_listar: un CAF que caf_v1_listar muestra puede no
    estar en esa primera página (los más antiguos), y entonces la respuesta es `CAF_NO_ENCONTRADO` aunque el CAF exista.
    Hoy la API no tiene cómo reobtener ese CAF. Un valor que no es un entero mayor o igual a 1 (`abc`, vacío, `1.5`,
    `0`, uno mayor que 2147483647), o el parámetro repetido, responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el
    certificado ni el SII. Pase el mismo `ambiente` explícito, 0 o 1, que usó en caf_v1_listar: con otro número las dos
    operaciones no corren en el mismo ambiente. Y a diferencia de caf_v1_listar, el certificado se valida en producción
    aunque pida `ambiente=0`.
    """
    rut: str
    """RUT de la empresa."""
    tipoDocumento: int
    """Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39 y 41 boletas, 56 nota de
    débito, 61 nota de crédito, entre otros.
    """


class CafSinRevisar(TypedDict, total=False):
    """Algo que no se pudo revisar: un tramo de CAF de un tipo, o un tipo entero."""

    FolioFinal: int | None
    """Último folio del tramo que no se pudo revisar, incluido. Nulo cuando no se pudo revisar el tipo entero."""
    FolioInicial: int | None
    """Primer folio del tramo que no se pudo revisar. Nulo cuando no se pudo revisar el tipo entero."""
    Motivo: str | None
    """Por qué no se pudo revisar: `SIN_PERMISO` (el certificado no tiene permiso sobre el tipo), `CAF_EXCEDE_TOPE`
    (el CAF tiene más folios de los que el SII permite consultar de una vez) o `DATOS_INCONSISTENTES` (el SII informó
    datos que no cuadran).
    """
    TipoDocumento: int
    """Tipo del documento DTE que no se pudo revisar."""


class CafVencidoPorAnular(TypedDict, total=False):
    """Un CAF vencido con folios disponibles. Sus límites reales, su fecha, su vencimiento y los tramos de folios que
    el SII todavía no recibió ni anuló.
    """

    CafFinal: int
    """Último folio del CAF, incluido: es el valor de cafFinal para anular."""
    CafInicial: int
    """Primer folio del CAF: es el valor de cafInicial para anular."""
    Disponibles: int
    """Folios del CAF que el SII todavía no recibió ni anuló. Pueden incluir folios ya usados en documentos que aún
    no se enviaron al SII. No reemplazan al foliado propio para decidir qué folios anular.
    """
    Fecha: str | None
    """Fecha de autorización del CAF en el SII, en formato yyyy-MM-dd."""
    FechaVencimiento: str | None
    """Primer día en que el CAF ya no vale según la Res. Ex. SII N° 58/2017, en formato yyyy-MM-dd. Desde ese día el
    SII rechaza los documentos con folios de este CAF.
    """
    TipoDocumento: int
    """Tipo del documento DTE del CAF."""
    TramosDisponibles: "list[RangoFolio] | None"
    """Los tramos de folios disponibles del CAF, ordenados de menor a mayor. Nunca es nula."""


class CafVencidosParams(TypedDict):
    """Los parámetros de `cliente.caf.vencidos()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 no da error y corre en homologación. En caf_v1_reobtener, ese
    mismo número corre en producción: use 0 o 1.
    """
    continuar: NotRequired[str]
    """El valor de `Continuar` de la respuesta anterior, tal cual, para seguir la revisión donde quedó. Sin él, o
    vacío, la revisión empieza desde el principio. Es opaco: no lo arme ni lo modifique. Solo se valida su forma: un
    valor que no tiene la forma de los que devuelve la API responde `PARAMETRO_FUERA_DE_RANGO`, antes de validar el
    certificado; uno armado a mano, o de otro RUT o ambiente, se acepta y puede saltear parte de la revisión. Envíe
    exactamente el que devolvió la respuesta anterior para el mismo RUT y ambiente.
    """
    rut: str
    """RUT de la empresa."""


class Certificacion(TypedDict, total=False):
    """Datos de la certificación."""

    Actecos: "list[Acteco] | None"
    """Activiades economicas."""
    ClasificacionError: int
    """Clasificación del error, cuando la certificación está en estado de error."""
    CodigoError: str | None
    """Codigo de error."""
    Comentario: str | None
    """Comentario del estado. Util cuando se encuentra en error."""
    Direccion: str | None
    """Direccion (Leida desde el SII)"""
    DireccionModificada: str | None
    """Direccion modificada"""
    DireccionRegional: str | None
    """Direccion regional (Leida desde el SII)"""
    DireccionRegionalModificada: str | None
    """Direccion regional modificada"""
    Estado: int
    """Estado actual de la certificación."""
    Etapa: int
    """Etapa en que se encuentra la certificación."""
    Fecha: str
    """Fecha de creacion."""
    FechaEstado: str
    """Fecha del estado."""
    Giro: str | None
    """Giro comercial (Leida desde el SII)"""
    GiroModificado: str | None
    """Giro comercial modificada"""
    HorasEnEstado: int | None
    """Horas completas (unidad: horas; se trunca hacia abajo: 3 h 59 min son 3) que la certificación lleva sin que
    cambie nada de lo que se ve en esta respuesta. Se mide desde la más reciente entre `FechaEstado` y la fecha del
    último `CodigoError`, en hora de Chile. Un desfase de reloj devuelve 0; `null` significa que la certificación no
    tiene ninguna fecha de referencia. Un cambio de `PasoEnSII` que no mueva el estado interno de la certificación no lo
    reinicia.
    """
    PasoEnSII: int
    """Paso en que se encuentra la certificación cuando su `Etapa` es `ConfiguracionSII` (2)."""
    Productos: "list[Producto] | None"
    """Listado de productos."""
    RUT: str | None
    """RUT de la empresa que se certifica."""
    RazonSocial: str | None
    """Razon social (Leida desde el SII)"""
    RazonSocialModificada: str | None
    """Razon social modificada"""
    Reinicios: int
    """Cuántas veces se reinició esta certificación a pedido de alguien (unidad: veces; entero mayor o igual a 0,
    nunca `null`). Cuenta los reinicios por la API y los del portal de administración; no cuenta los reintentos
    automáticos del proceso. El contador es por certificación y arranca en 0.
    """
    Servicios: "list[Servicio] | None"
    """Listado de servicios."""
    Sets: list[int] | None
    """SETs para certificar."""


class CertificacionesV1ActualizarCasillasIntercambioParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.actualizar_casillas_intercambio()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en **producción**:
    páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error: la operación corre en
    producción, el default. Un número distinto de 0 y 1 tampoco da error y también corre en producción.
    """
    correoContactoEmpresa: str
    """Correo de contacto entre empresas. Obligatorio: si falta en la query string, la API responde 404 (no 400),
    antes de validar la credencial.
    """
    correoContactoSii: str
    """Correo de contacto con el SII. Obligatorio: si falta en la query string, la API responde 404 (no 400), antes
    de validar la credencial.
    """
    rut: str
    """RUT de la empresa."""


class CertificacionesV1ActualizarParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.actualizar()`."""

    Certificado: NotRequired["Certificado | None"]
    """Actualizar los datos del certificado. (v2+)"""
    Direccion: NotRequired[str | None]
    """Direccion"""
    DireccionRegional: NotRequired[str | None]
    """Direccion regional"""
    Giro: NotRequired[str | None]
    """Giro comercial"""
    Productos: NotRequired["list[Producto] | None"]
    """Listado de productos. (nombre;precio)"""
    RazonSocial: NotRequired[str | None]
    """Razon social"""
    Referencia: NotRequired[str | None]
    """Referencia"""
    Servicios: NotRequired["list[Servicio] | None"]
    """Listado de servicios. (nombre;precio)"""
    Sets: NotRequired[list[int] | None]
    """Sets a certificar."""
    rut: str
    """RUT de la empresa"""


class CertificacionesV1BuscarParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.buscar()`."""

    Estado: NotRequired[str]
    """Nombre o número de `EstadoCertificacion` (Creada, EnProgreso, Completada, Error), sensible a mayúsculas;
    inválido → 500 del framework. Se aplica **después de paginar**.
    """
    Estapa: NotRequired[str]
    """Nombre o número de `EtapaCertificacion` (VerificacionSII, IngresoDatos, ConfiguracionSII, DeclaracionFinal,
    Completada), sensible a mayúsculas; inválido → 500 del framework. **Así se llama**: `Etapa` se ignora sin aviso. Se
    aplica **después de paginar**.
    """
    Fecha: NotRequired[str]
    """`aaaammdd-aaaammdd`: certificaciones con algún cambio de estado en el rango. Sin fin, hasta ahora. El fin
    cuenta desde las 00:00 de ese día, así que el día final queda prácticamente afuera. Se aplica antes de paginar.
    Formato inválido → 500 del framework.
    """
    PasoEnSII: NotRequired[str]
    """Nombre o número de `PasoCertificacion` (Ninguno, Postulacion, Prueba, Simulacion, Intercambio,
    MuestrasImpresas), sensible a mayúsculas; inválido → 500 del framework. Se aplica **después de paginar**.
    """
    RUT: NotRequired[str]
    """RUT de la empresa, comparado tal cual, sin normalizar: sin puntos, con guion y la K en mayúscula. Se aplica
    antes de paginar.
    """
    cantidadPorPagina: int
    """Filas por página. La API no impone tope; se recomienda no pasar de 100."""
    pagina: int
    """Página, desde 1. Menor que 1 produce un 500."""


class CertificacionesV1ConsultarParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.consultar()`."""

    rut: str
    """RUT de la empresa"""


class CertificacionesV1CrearParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.crear()`."""

    CertData: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Sets: NotRequired[list[int] | None]
    """Listado de sets a certificar."""
    TodosSets: NotRequired[bool]
    """Certificar todos los sets posibles según el SII. Si es `true`, `Sets` se ignora."""
    rut: str
    """RUT de la empresa"""


class CertificacionesV1DeclararCumplimientoParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.declarar_cumplimiento()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    correoContactoEmpresa: NotRequired[str]
    """Correo de contacto entre empresas. (opcional)"""
    correoContactoSii: NotRequired[str]
    """Correo de contacto SII. (opcional)"""
    rut: str
    """RUT de la empresa."""


class CertificacionesV1IniciarParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.iniciar()`."""

    Certificado: NotRequired["Certificado | None"]
    """Actualizar los datos del certificado. (v2+)"""
    Direccion: NotRequired[str | None]
    """Direccion"""
    DireccionRegional: NotRequired[str | None]
    """Direccion regional"""
    Giro: NotRequired[str | None]
    """Giro comercial"""
    Productos: NotRequired["list[Producto] | None"]
    """Listado de productos. (nombre;precio)"""
    RazonSocial: NotRequired[str | None]
    """Razon social"""
    Referencia: NotRequired[str | None]
    """Referencia"""
    Servicios: NotRequired["list[Servicio] | None"]
    """Listado de servicios. (nombre;precio)"""
    Sets: NotRequired[list[int] | None]
    """Sets a certificar."""
    rut: str
    """RUT de la empresa"""


class CertificacionesV1ReiniciarParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.reiniciar()`."""

    Certificado: NotRequired["Certificado | None"]
    """Actualizar los datos del certificado. (v2+)"""
    Direccion: NotRequired[str | None]
    """Direccion"""
    DireccionRegional: NotRequired[str | None]
    """Direccion regional"""
    Giro: NotRequired[str | None]
    """Giro comercial"""
    Motivo: NotRequired[str | None]
    """Motivo por el cual se reinicia la certificación."""
    Paso: NotRequired[int]
    Productos: NotRequired["list[Producto] | None"]
    """Listado de productos. (nombre;precio)"""
    RazonSocial: NotRequired[str | None]
    """Razon social"""
    Referencia: NotRequired[str | None]
    """Referencia"""
    Servicios: NotRequired["list[Servicio] | None"]
    """Listado de servicios. (nombre;precio)"""
    Sets: NotRequired[list[int] | None]
    """Sets a certificar."""
    rut: str
    """RUT de la empresa."""


class CertificacionesV1StatsParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v1.stats()`."""


class CertificacionesV2ActualizarParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v2.actualizar()`."""

    Certificado: NotRequired["Certificado | None"]
    """Actualizar los datos del certificado. (v2+)"""
    Direccion: NotRequired[str | None]
    """Direccion"""
    DireccionRegional: NotRequired[str | None]
    """Direccion regional"""
    Giro: NotRequired[str | None]
    """Giro comercial"""
    Productos: NotRequired["list[Producto] | None"]
    """Listado de productos. (nombre;precio)"""
    RazonSocial: NotRequired[str | None]
    """Razon social"""
    Referencia: NotRequired[str | None]
    """Referencia"""
    Servicios: NotRequired["list[Servicio] | None"]
    """Listado de servicios. (nombre;precio)"""
    Sets: NotRequired[list[int] | None]
    """Sets a certificar."""
    rut: str
    """RUT de la empresa"""


class CertificacionesV2CrearParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v2.crear()`."""

    CertData: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Sets: NotRequired[list[int] | None]
    """Listado de sets a certificar."""
    TodosSets: NotRequired[bool]
    """Certificar todos los sets posibles según el SII. Si es `true`, `Sets` se ignora."""
    rut: str
    """RUT de la empresa"""


class CertificacionesV2IniciarParams(TypedDict):
    """Los parámetros de `cliente.certificaciones.v2.iniciar()`."""

    Certificado: NotRequired["Certificado | None"]
    """Actualizar los datos del certificado. (v2+)"""
    Direccion: NotRequired[str | None]
    """Direccion"""
    DireccionRegional: NotRequired[str | None]
    """Direccion regional"""
    Giro: NotRequired[str | None]
    """Giro comercial"""
    Productos: NotRequired["list[Producto] | None"]
    """Listado de productos. (nombre;precio)"""
    RazonSocial: NotRequired[str | None]
    """Razon social"""
    Referencia: NotRequired[str | None]
    """Referencia"""
    Servicios: NotRequired["list[Servicio] | None"]
    """Listado de servicios. (nombre;precio)"""
    Sets: NotRequired[list[int] | None]
    """Sets a certificar."""
    rut: str
    """RUT de la empresa"""


class Certificado(TypedDict, total=False):
    """Datos del certificado digital."""

    Contrasenna: str
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: str
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""


class CertificadosDescargarECertParams(TypedDict):
    """Los parámetros de `cliente.certificados.descargar_e_cert()`."""

    Contrasenna: NotRequired[str | None]
    """Contraseña de la cuenta en E-Cert. Dato sensible: no se registra en logs del integrador."""
    ContrasennaPfx: NotRequired[str | None]
    """Contraseña con la que E-Cert protege el PFX descargado. Dato sensible: no se registra en logs del integrador."""
    Usuario: NotRequired[str | None]
    """Usuario que viene en el correo de E-cert de descarga."""


class CertificadosSolicitarParams(TypedDict):
    """Los parámetros de `cliente.certificados.solicitar()`."""

    Empresa: NotRequired["Empresa | None"]
    """Datos de la empresa."""
    Subscriptor: NotRequired["Subscriptor | None"]
    """Datos del representante legal."""


class CertificadosValidarParams(TypedDict):
    """Los parámetros de `cliente.certificados.validar()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    actualizar: NotRequired[bool]
    """Actualiza los permisos, si el certificado es admin, pero no tiene los permisos, (enviar, consultar, obtener,
    firmar, anular). Por defecto no se actualiza, solo se consulta. Pasar \"true\" para actualizar. Solo se acepta con
    ambiente Homologacion: con Produccion responde DATOS_INVALIDOS.
    """
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII contra el que se valida el certificado: 0 = Homologación (certificación), 1 = Producción. Si
    se omite, valida en **producción**: páselo siempre explícito. Un certificado habilitado solo en uno de los dos
    ambientes queda rechazado al validar contra el otro. Con `actualizar=true` solo se acepta 0: con producción responde
    `DATOS_INVALIDOS`. Un valor que no es un número (por ejemplo `prod`) no da error: valida en producción, el default.
    Un número distinto de 0 y 1 no da error y valida en homologación.
    """
    rut: str
    """RUT de la empresa."""


class ConsultaMasivaRestultadoCAF(TypedDict, total=False):
    """Un CAF emitido para el RUT y el tipo de documento consultados: su rango de folios, la fecha y quién lo pidió."""

    Cantidad: int
    """Cantidad de folios en el CAF."""
    Dueno: str | None
    """Nombre de la persona que generó el CAF en el SII."""
    Fecha: str | None
    """Fecha del CAF, como la informa el SII, en formato dd-mm-aaaa."""
    FolioFinal: int
    """Folio final del CAF."""
    FolioInicial: int
    """Folio inicial del CAF."""
    RUTDueno: str | None
    """RUT de la persona que generó el CAF en el SII."""


class ConsultaMasivaRestultadoListar(TypedDict, total=False):
    """Los CAF de una empresa para un tipo de documento: la respuesta de caf_v1_listar y de
    caf_v1_anulacion_masiva_listar.
    """

    Cafs: "list[ConsultaMasivaRestultadoCAF] | None"
    """Un elemento por CAF. En caf_v1_listar nunca es nula: es una lista vacía si el SII no lista CAF de ese tipo
    para la empresa.
    """


class ConteoDeFolios(TypedDict, total=False):
    """Cantidad de folios en cada estado."""

    Anulados: int
    """Folios anulados en el SII."""
    Disponibles: int
    """Folios que el SII todavía no recibió ni anuló: puede incluir folios ya usados en documentos que aún no se
    enviaron al SII. No reemplaza al foliado propio para decidir qué folios emitir ni qué folios anular.
    """
    Utilizados: int
    """Folios de documentos que el SII ya recibió."""


class CrearCertificacion(TypedDict, total=False):
    """Datos para crear una certificación: el certificado digital (PFX en base64 y su contraseña) y los sets a
    certificar.
    """

    CertData: str
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    Contrasenna: str
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Sets: list[int] | None
    """Listado de sets a certificar."""
    TodosSets: bool
    """Certificar todos los sets posibles según el SII. Si es `true`, `Sets` se ignora."""


class DatosReiniciar(TypedDict, total=False):
    """Reinicia la certificación y, opcionalmente, actualiza sus datos."""

    Certificado: "Certificado | None"
    """Actualizar los datos del certificado. (v2+)"""
    Direccion: str | None
    """Direccion"""
    DireccionRegional: str | None
    """Direccion regional"""
    Giro: str | None
    """Giro comercial"""
    Motivo: str | None
    """Motivo por el cual se reinicia la certificación."""
    Paso: int
    Productos: "list[Producto] | None"
    """Listado de productos. (nombre;precio)"""
    RazonSocial: str | None
    """Razon social"""
    Referencia: str | None
    """Referencia"""
    Servicios: "list[Servicio] | None"
    """Listado de servicios. (nombre;precio)"""
    Sets: list[int] | None
    """Sets a certificar."""


class DescargaCertificado(TypedDict, total=False):
    """Datos para descargar un certificado."""

    Contrasenna: str | None
    """Contraseña de la cuenta en E-Cert. Dato sensible: no se registra en logs del integrador."""
    ContrasennaPfx: str | None
    """Contraseña con la que E-Cert protege el PFX descargado. Dato sensible: no se registra en logs del integrador."""
    Usuario: str | None
    """Usuario que viene en el correo de E-cert de descarga."""


class DescargaDeRespaldo(TypedDict, total=False):
    """La URL firmada del archivo y hasta cuándo sirve."""

    url: str
    """URL del archivo .zip, firmada y válida por 15 minutos. Pídala con un GET **sin** el header `Authorization` ni
    ningún otro de esta API: lleva su propia firma. El archivo baja con el nombre `mipyme-backup-<RUT>.zip`.
    """
    vence: str
    """Hasta cuándo sirve `url`, `yyyy-MM-ddTHH:mm:ss` con el desfase horario (`-03:00`)."""


class DetalleDeCaf(TypedDict, total=False):
    """El detalle de un CAF. Sus límites reales y su fecha, y sus folios por estado solo de la parte del CAF que cae
    en el rango consultado.
    """

    Anulados: int
    """Folios del CAF dentro del rango consultado que están anulados en el SII."""
    CafFinal: int
    """Último folio del CAF, incluido. Es el límite real del CAF aunque el rango consultado termine antes: es el
    valor de cafFinal para anular.
    """
    CafInicial: int
    """Primer folio del CAF. Es el límite real del CAF aunque el rango consultado empiece después: es el valor de
    cafInicial para anular.
    """
    Disponibles: int
    """Folios disponibles del CAF dentro del rango consultado: el SII todavía no los recibió ni los anuló. Pueden
    incluir folios ya usados en documentos que aún no se enviaron al SII. No reemplazan al foliado propio para decidir
    qué folios emitir ni qué folios anular.
    """
    DisponiblesSinVerificar: bool
    """En boletas (tipos 39 y 41), `true` si el CAF se autorizó antes de que las boletas se enviaran al SII una por
    una. Cuando es `true`, los `Disponibles` de ese CAF pueden incluir folios ya usados y no deben tomarse de esta
    respuesta para anular: qué folios de ese CAF anular lo dice el foliado propio. `false` en cualquier otro caso.
    """
    Fecha: str | None
    """Fecha de autorización del CAF en el SII, en formato yyyy-MM-dd."""
    Rangos: "RangosPorEstado | None"
    """Los tramos de folios del CAF dentro del rango consultado, por estado."""
    Utilizados: int
    """Folios del CAF dentro del rango consultado que el SII ya recibió en un documento."""


class Documento(TypedDict, total=False):
    """Información de los documento permitidos/denegados en el SII."""

    Codigo: str | None
    """Codigo del tipo de documento."""
    FechaDenegado: str | None
    """Denegado desde."""
    FechaPermitido: str | None
    """Permitido desde."""
    Nombre: str | None
    """Nombre del documento."""


class Empresa(TypedDict, total=False):
    """Datos de la empresa."""

    Area: str | None
    """Area, departamento o giro."""
    Ciudad: str
    """Ciudad."""
    Comuna: str
    """Comuna."""
    Direccion: str
    """Direccion."""
    Nombre: str
    """Nombre de la empresa."""
    Region: str
    """Región, con el nombre exacto de la lista de la API: la comparación es literal y casi todos los nombres
    terminan en un espacio (p. ej. «METROPOLITANA DE SANTIAGO »).
    """
    Rut: str
    """Cedula de identidad (RUT)."""


class EmpresaInfo(TypedDict, total=False):
    """Informacion de una empresa."""

    Actecos: "list[Acteco] | None"
    """Activiades economicas."""
    Direccion: str | None
    """Direccion (Leida desde el SII)"""
    DireccionRegional: str | None
    """Direccion regional (Leida desde el SII)"""
    DocumentosHomo: "list[Documento] | None"
    """Documentos registrados en el SII (Homologación)."""
    DocumentosProd: "list[Documento] | None"
    """Documentos registrados en el SII (Producíón)."""
    FechaResolucion: str | None
    """Fecha de resolución (Producción)."""
    FechaResolucionHomo: str | None
    """Fecha de resolución (Certificación/Homologación)."""
    FormaActuacionRepresentantes: str | None
    """Forma de actuación de los representantes legales (ej. \"Cualquiera\"), según el SII. Solo con
    representantes=true; si no, null.
    """
    Giro: str | None
    """Giro comercial (Leida desde el SII)"""
    NumeroResolucion: int
    """Número de resolución (Producción)."""
    NumeroResolucionHomo: int
    """Número de resolución (Certificación/Homologación)."""
    RUT: str | None
    """RUT de la empresa consultada, normalizado por la API."""
    RazonSocial: str | None
    """Razon social (Leida desde el SII)"""
    RepresentantesLegales: "list[RepresentanteLegal] | None"
    """Representantes legales vigentes registrados en el SII. Solo con representantes=true; si no, null. Si Mi SII no
    responde, lista vacía.
    """
    Sucursales: "list[Sucursal] | None"
    """Sucursales registradas en el SII."""


class EmpresasDatosParams(TypedDict):
    """Los parámetros de `cliente.empresas.datos()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    representantes: NotRequired[bool]
    """Si es \"true\", agrega los representantes legales vigentes y su forma de actuación, leídos de Mi SII
    (producción). Suma dos consultas al SII, por eso no se incluyen por defecto: sin el parámetro, RepresentantesLegales
    y FormaActuacionRepresentantes vienen en null.
    """
    rut: str
    """RUT de la empresa."""


class EmpresasPermisosParams(TypedDict):
    """Los parámetros de `cliente.empresas.permisos()`."""

    Contrasenna: NotRequired[str]
    """Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato sensible: no se
    registra en logs del integrador.
    """
    Data: NotRequired[str]
    """PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador."""
    ambiente: NotRequired[Literal[0, 1]]
    """Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. El segmento es opcional en la API: si se
    omite, opera en **producción**. Páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da
    error: la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
    homologación.
    """
    rutEmpresa: str
    """RUT de la empresa."""
    rutUsuario: str
    """RUT del usuario."""


class ErrorFramework(TypedDict, total=False):
    """Error de ASP.NET Web API: verbo incorrecto, media type no soportado, parámetro de query obligatorio ausente
    (404), parámetro que no convierte (400), request sin credenciales (401) o excepción no controlada. Una URL que no
    corresponde a ninguna operación en general no llega a la API y no responde con este objeto, sino con una página HTML
    del servidor web (inferido del código, no verificado contra el servidor desplegado).
    """

    ExceptionMessage: str
    ExceptionType: str
    Message: str
    MessageDetail: str
    StackTrace: str | None


class Estadisticas(TypedDict, total=False):
    """Estadisticas de las certificaciones."""

    PorEstado: dict[str, int] | None
    """Certificaciones en cada estado."""
    PorEtapa: dict[str, int] | None
    """Certificaciones en cada etapa."""
    PorPasoEnSII: dict[str, int] | None
    """Certificaciones en cada paso."""
    Total: int
    """Total de certificaciones."""


class EstadoDePortabilidad(TypedDict, total=False):
    """En qué va la portabilidad de una empresa: lo mismo que el widget le muestra. Las claves vienen siempre, en el
    orden de esta tabla, con `null` explícito. Los ejemplos de la referencia muestran las claves ordenadas
    alfabéticamente: el orden real es el de esta tabla. Puede sumar claves nuevas al final en una versión menor: ignore
    las que no conozca.
    """

    accion: "EstadoDePortabilidadAccion | None"
    """`null`, o lo que el proceso espera para seguir: el mismo código de la acción requerida que muestra el widget y
    que lleva el aviso `portabilidad.requiere_accion`.
    """
    actualizado: str
    """Cuándo se calculó la respuesta: `aaaa-MM-ddTHH:mm:ss` con el desfase horario de Chile, `-03:00` o `-04:00`
    según la época del año. Puede tener hasta 10 segundos.
    """
    avance: "EstadoDePortabilidadAvance | None"
    """En qué va la copia de los documentos desde el SII. No es `null` exactamente cuando `pantalla` es
    `respaldando`. Da el número de documentos, no un porcentaje ni un tiempo estimado. El número cambia cada pocos
    minutos.
    """
    etapas: "list[EstadoDePortabilidadEtapas]"
    """Las cinco etapas de la certificación, siempre en este orden."""
    finalizada: bool
    """`true` solo cuando `pantalla` es `cierre`."""
    pantalla: str
    """La pantalla del widget. `certificado` es el comienzo (también para un RUT que su cuenta no conoce);
    `preparando` y `certificando`, la certificación en curso; `accion_requerida`, el proceso espera algo (ver `accion`);
    `respaldando`, la copia de los documentos desde el SII (ver `avance`); `declarar` y `declarando`, la declaración
    ante el SII; `esperando_resolucion`, la espera de la resolución; `cierre`, terminó.
    """
    paso: int
    """El paso del widget, de 1 a 8."""
    resolucion: "EstadoDePortabilidadResolucion | None"
    """`null`, o la resolución del SII, cuando ya la hay."""
    resumen: "EstadoDePortabilidadResumen | None"
    """`null`, o los contadores del respaldo terminado."""
    rut: str
    """El RUT consultado, sin puntos, con guion y `K` mayúscula."""
    siguiente_consulta_en: int
    """En cuántos segundos conviene volver a consultar. `0`: no hace falta volver a consultar hasta que algo cambie
    de su lado (por ejemplo, la empresa vuelve a abrir el widget).
    """


class EstadoDePortabilidadAccion(TypedDict, total=False):
    codigo: str
    """El código de la acción, por ejemplo `CERT_EXPIRADO` o `RESPALDO_FALLIDO`."""


class EstadoDePortabilidadAvance(TypedDict, total=False):
    completos: int | None
    """Cuántos ya se copiaron, de 0 a `listados`; `null` junto con `listados`."""
    etapa: str
    """`buscando`: todavía se arma la lista de documentos. `copiando`: se copian. `revisando`: se revisan los
    copiados y se completan los que faltan. `reintentando`: el último intento no copió ningún documento y se vuelve a
    intentar solo; los contadores siguen.
    """
    listados: int | None
    """Cuántos documentos hay que copiar; `null` mientras no se sabe."""
    proximo_intento: str | None
    """Cuándo se vuelve a intentar, con el desfase horario de Chile, si la copia está en espera; `null` si no lo
    está.
    """


class EstadoDePortabilidadEtapas(TypedDict, total=False):
    clave: str
    """La etapa."""
    estado: str
    """Si la etapa está hecha, en curso o pendiente."""


class EstadoDePortabilidadResolucion(TypedDict, total=False):
    fecha: str | None
    """La fecha de la resolución, `aaaa-MM-dd`, o `null` si no se conoce."""
    numero: int
    """El número de la resolución."""


class EstadoDePortabilidadResumen(TypedDict, total=False):
    emitidos: int | None
    """Documentos emitidos en el respaldo."""
    faltantes: int | None
    """Documentos que no se pudieron copiar."""
    recibidos: int | None
    """Documentos recibidos en el respaldo."""


class ListaDeRespaldos(TypedDict, total=False):
    """Los respaldos de una empresa, el más nuevo primero."""

    respaldos: "list[Respaldo]"
    """Los respaldos, el más nuevo primero; vacía si no hay ninguno que mostrar."""


class NuevaSesionDePortabilidad(TypedDict, total=False):
    """Los datos para crear una sesión del widget de portabilidad. Las claves van en snake_case."""

    email: str | None
    """Correo de notificaciones del usuario final. Opcional."""
    escenario: str | None
    """Solo con `prueba` en `true`: el guion que recorre la sesión de prueba. Con `escenario`, el guion de la empresa
    empieza de cero; sin él, sigue donde iba (`camino_feliz` si es la primera). Si no quiere elegir uno, omítalo o mande
    `null`.
    """
    prueba: bool
    """true para una sesión de prueba. Por omisión, false."""
    referencia_externa: str | None
    """Su identificador del usuario o del trámite, de hasta 100 caracteres. Opcional."""
    rut: str
    """RUT de la empresa, con o sin puntos y con guion. Es el único RUT que la sesión puede leer."""
    url_retorno: str | None
    """URL https a la que vuelve el usuario al terminar. Opcional."""


class PendienteDeUltimoFolio(TypedDict, total=False):
    """Una generacion de detalle del RCV que el SII tiene en curso para la empresa."""

    Id: str | None
    """Identificador opaco de la solicitud en el SII."""
    Periodo: str | None
    """Periodo (yyyy-MM) que esa solicitud cubre."""


class PortabilidadEstadoParams(TypedDict):
    """Los parámetros de `cliente.portabilidad.estado()`."""

    rut: NotRequired[str]
    """Obligatorio. El RUT de la empresa, con o sin puntos y con guion y dígito verificador (`11111111-1` o
    `11.111.111-1`, `k` en minúscula o mayúscula). Sin él, o con un RUT inválido, la respuesta es el 500
    `ERROR_GENERAL`.
    """


class PortabilidadSesionesParams(TypedDict):
    """Los parámetros de `cliente.portabilidad.sesiones()`."""

    email: NotRequired[str | None]
    """Correo de notificaciones del usuario final. Opcional."""
    escenario: NotRequired[str | None]
    """Solo con `prueba` en `true`: el guion que recorre la sesión de prueba. Con `escenario`, el guion de la empresa
    empieza de cero; sin él, sigue donde iba (`camino_feliz` si es la primera). Si no quiere elegir uno, omítalo o mande
    `null`.
    """
    prueba: NotRequired[bool]
    """true para una sesión de prueba. Por omisión, false."""
    referencia_externa: NotRequired[str | None]
    """Su identificador del usuario o del trámite, de hasta 100 caracteres. Opcional."""
    rut: str
    """RUT de la empresa, con o sin puntos y con guion. Es el único RUT que la sesión puede leer."""
    url_retorno: NotRequired[str | None]
    """URL https a la que vuelve el usuario al terminar. Opcional."""


class Producto(TypedDict, total=False):
    """Datos del producto."""

    Nombre: str | None
    """Nombre del producto."""
    Precio: int
    """Precio del producto."""


class RangoFolio(TypedDict, total=False):
    """Un tramo de folios, con los dos extremos incluidos."""

    FolioFinal: int
    """Último folio del tramo, incluido."""
    FolioInicial: int
    """Primer folio del tramo."""


class RangoFolioAnulado(TypedDict, total=False):
    """Un rango de folios anulados."""

    Cantidad: int
    """Cantidad de folios del rango, con los dos extremos incluidos: FolioFinal - FolioInicial + 1 (de 1667 a 2166
    son 500; de 900 a 950, 51). Es de solo lectura: la calcula la API.
    """
    FolioFinal: int
    """Ultimo folio anulado del rango, incluido."""
    FolioInicial: int
    """Primer folio anulado del rango."""


class RangosPorEstado(TypedDict, total=False):
    """Los tramos de folios de un CAF, separados por estado. Cada lista viene ordenada de menor a mayor y vacía
    cuando no hay folios en ese estado; nunca es nula.
    """

    Anulados: "list[RangoFolio] | None"
    """Tramos de folios anulados en el SII."""
    Disponibles: "list[RangoFolio] | None"
    """Tramos de folios que el SII todavía no recibió ni anuló. Pueden incluir folios ya usados en documentos que aún
    no se enviaron al SII. No reemplazan al foliado propio para decidir qué folios emitir ni qué folios anular.
    """
    Utilizados: "list[RangoFolio] | None"
    """Tramos de folios de documentos que el SII ya recibió."""


class RepresentanteLegal(TypedDict, total=False):
    """Representante legal de la empresa, según el SII (Mi SII, Datos tributarios, Estructura legal y societaria)."""

    FechaInicio: str | None
    """Fecha desde la cual es representante legal vigente (yyyy-MM-dd)."""
    Nombre: str | None
    """Nombre o razón social del representante."""
    Rut: str | None
    """RUT del representante, con dígito verificador (ej. 22222222-2)."""


class Respaldo(TypedDict, total=False):
    """Un respaldo MiPyme: el bloque `respaldo` del aviso por webhook con su `id` adelante. Las claves vienen siempre
    en el orden de esta tabla y con `null` explícito; `codigo` aparece solo con `fallido`. Los ejemplos de la referencia
    muestran las claves ordenadas alfabéticamente: el orden real es el de esta tabla.
    """

    bytes: int | None
    """Tamaño del archivo .zip en bytes."""
    catalogo: str | None
    """Cómo salió el catálogo de productos del archivo: `normalizado` (agrupado) o `sin_normalizar` (tal como vino en
    los documentos). El archivo vale igual en los dos casos.
    """
    codigo: str | None
    """Solo con `fallido` (y entonces siempre presente, aunque sea `null`): por qué falló, por ejemplo
    `SIN_ACCESO_MIPYME`. Es un código del respaldo, no un error de la API.
    """
    completo_hasta: str | None
    """Fecha (`yyyy-MM-dd`) hasta la que el respaldo trae los documentos de la empresa."""
    disponible_hasta: str | None
    """El último día (`yyyy-MM-dd`, hora de Chile) en que el archivo se puede descargar: ese día entero, hasta las
    23:59:59. Desde las 00:00 del día siguiente el respaldo está `vencido`. Con `listo`, siempre una fecha; con
    `vencido`, la fecha si llegó a estar listo, y `null` si venció sin haber estado listo (no hubo archivo); con
    `en_proceso` y `fallido`, `null`.
    """
    documentos: "RespaldoDocumentos"
    """Cuántos documentos tiene el archivo; `null` mientras no se sepa."""
    estado: str
    """`en_proceso`: el archivo se está armando. `listo`: se puede descargar hasta `disponible_hasta`, inclusive.
    `fallido`: terminó con un error y no hay archivo (el motivo en `codigo`). `vencido`: pasó `disponible_hasta` y el
    archivo ya no se entrega.
    """
    id: str
    """Identificador del respaldo, 32 caracteres hexadecimales en minúscula."""
    url: str | None
    """Con `listo`, la URL de la descarga en esta API (`.../v1/respaldos/{id}/descargar`), que se llama con su
    usuario y su APIKey. `null` en los demás estados, y también en un `listo` mientras la API no publique esa URL:
    descargue entonces con `respaldos_v1_descargar` y el `id`.
    """


class RespaldoDocumentos(TypedDict, total=False):
    emitidos: int | None
    """Documentos emitidos en el archivo."""
    faltantes: int | None
    """Documentos que el portal del SII listó pero no se pudieron bajar o leer; van detallados en `faltantes.json`,
    dentro del archivo.
    """
    recibidos: int | None
    """Documentos recibidos en el archivo."""


class RespaldosConsultarParams(TypedDict):
    """Los parámetros de `cliente.respaldos.consultar()`."""

    id: str
    """Identificador del respaldo: 32 caracteres hexadecimales en minúscula, el `id` del listado o el que va en la
    `url` del aviso.
    """


class RespaldosDescargarParams(TypedDict):
    """Los parámetros de `cliente.respaldos.descargar()`."""

    id: str
    """Identificador del respaldo, el `id` del listado o el que va en la `url` del aviso."""


class RespaldosListarParams(TypedDict):
    """Los parámetros de `cliente.respaldos.listar()`."""

    rut: NotRequired[str]
    """RUT de la empresa, con o sin puntos y con guion (`11111111-1` o `11.111.111-1`). Sin guion, la API lo pone
    antes del último carácter: `111111111` se lee `11111111-1`.
    """


class RestultadoConsultaFolios(TypedDict, total=False):
    """Resultado de la consulta de uso folios."""

    Cafs: "list[CafAutorizado] | None"
    """Solo en el camino nuevo. Los CAF que el SII tiene autorizados para la empresa y el tipo, del más reciente al
    más antiguo, sin límite de 6 meses. Vacío con `SIN_CAF`; no viene con `EN_CURSO` ni con
    `CODE_ERROR_CERTIFICATE_PERM`. Se consulta en cada llamada: nunca se reutiliza un listado anterior.
    """
    ConsultadoEn: str | None
    """Solo con mesesVentana. Cuando se armo esta respuesta (ISO 8601, UTC)."""
    Fuente: str | None
    """Solo con mesesVentana. De donde salio el ultimo folio emitido: RCV (Registro de Compras y Ventas, boletas 39 y
    41) o CONSEMITIDOS (consulta de documentos emitidos, los demas tipos). Ausente cuando no se consulto ninguna fuente
    (SIN_CAF, EN_CURSO).
    """
    MesesRecorridos: int | None
    """Solo con mesesVentana. Cuantos periodos se consultaron de verdad en esta llamada (los que ya estaban en
    memoria no cuentan).
    """
    MesesVentanaEfectiva: int | None
    """Solo en el camino nuevo. Meses que se iban a recorrer: el menor entre `mesesVentana`, el máximo de la
    plataforma y los meses hasta el CAF más antiguo. Viene en toda respuesta del camino nuevo, en 0 cuando no se
    recorrió nada (`SIN_CAF`, `EN_CURSO`). Si no viene, la respuesta salió por el camino de siempre (sin `mesesVentana`,
    o el cliente no tiene habilitada la ventana extendida).
    """
    Pendiente: "PendienteDeUltimoFolio | None"
    """Solo con mesesVentana y estado RCV_EN_PROCESO. La generacion del detalle que el SII tiene en curso; la proxima
    llamada la reutiliza.
    """
    PeriodoUltimaEmision: str | None
    """Solo con mesesVentana y estado OK. Periodo (yyyy-MM) de la ultima emision encontrada."""
    Reintentable: bool | None
    """Solo con mesesVentana. Si repetir la misma llamada puede dar mas (WINDOW_PARTIAL, RCV_EN_PROCESO, EN_CURSO,
    ERROR_FUENTE).
    """
    ReintentarEnSegundos: int | None
    """Solo con mesesVentana y Reintentable true. En cuantos segundos conviene repetir."""
    UltimoAnulado: int | None
    """Ultimo folio anulado. (Puede ser nulo si ocurre algun error)"""
    UltimoAnuladoEstado: str | None
    """Posibles estados: `OK`; `CODE_ERROR_ENTERPRISE_IS_MYPYME` (la empresa usa el sistema de facturación del SII y
    no es posible ver los folios anulados); `CODE_ERROR_CERTIFICATE_PERM` (el titular del certificado no tiene permisos
    para ver los documentos emitidos); `ERROR` (error no controlado). En el camino nuevo (con `mesesVentana`) se calcula
    igual que en el de siempre, salvo en `SIN_CAF`, `EN_CURSO`, `CODE_ERROR_ENTERPRISE_IS_MYPYME` y el
    `CODE_ERROR_CERTIFICATE_PERM` del listado de CAF (ver `UltimoEnviadoEstado`), donde no se consulta y viene nulo,
    igual que `UltimoAnulado`. También viene nulo, con los dos campos, cuando a la consulta no le quedó tiempo para los
    anulados: no se consultaron, que no es lo mismo que `ERROR`.
    """
    UltimoEnviado: int | None
    """Ultimo folio enviado. (Puede ser nulo si ocurre algun error)"""
    UltimoEnviadoEstado: str | None
    """Camino de siempre (sin `mesesVentana`): `OK`; `NO_FOLIO_IN_6_MONTHS` (no se encontraron
    documentos en los últimos 6 meses); `CODE_ERROR_CERTIFICATE_PERM` (el titular del certificado no
    tiene permisos para ver los documentos emitidos); `ERROR` (error no controlado).

    Camino nuevo (con `mesesVentana` y la ventana extendida habilitada), cada estado con su
    `Reintentable`. `UltimoEnviado` es nulo salvo en `OK`.

    - `OK`: `UltimoEnviado` trae el último folio emitido y `PeriodoUltimaEmision`, el mes.
      Reintentable: no.
    - `NO_EMISSIONS_IN_WINDOW`: no hay emisiones en los meses recorridos; `Cafs` y
      `UltimoFolioAutorizado` sí vienen. Reintentable: no. Si `VentanaCubreTodosLosCaf` es true, se
      recorrió hasta el CAF más antiguo y pedir más meses no cambia nada. Si es false, la ventana se
      cortó antes: cuando `MesesVentanaEfectiva` es menor que el `mesesVentana` pedido, la cortó el
      máximo de la plataforma y pedir más tampoco cambia nada; cuando es igual, pudo cortarla el
      parámetro o el máximo (por omisión los dos son 36), y solo un `mesesVentana` mayor dice si hay
      más. También es false si el listado de CAF del SII no se pudo leer entero (una fila ilegible, o
      más páginas que las que se recorren): entonces puede faltar un CAF en `Cafs` y en
      `UltimoFolioAutorizado`, y repetir la consulta puede traerlo.
    - `SIN_CAF`: el SII no tiene CAF autorizados para la empresa y el tipo, o la empresa no tiene
      habilitado ese tipo para timbraje electrónico. `Cafs` vacío, sin `Fuente` ni anulados.
      Reintentable: no.
    - `WINDOW_PARTIAL`: se acabó el tiempo de la consulta antes de recorrer todos los meses.
      Reintentable: sí, en 5 segundos (`ReintentarEnSegundos`); los meses ya resueltos no se vuelven a
      consultar, así que cada reintento avanza.
    - `RCV_EN_PROCESO`: el SII sigue generando el detalle del Registro de Compras y Ventas (boletas);
      `Pendiente` dice cuál. Reintentable: sí, en 10 segundos; la llamada siguiente reutiliza esa
      misma generación.
    - `EN_CURSO`: otra consulta igual (mismo RUT, tipo y ambiente; las boletas 39 y 41 cuentan como
      el mismo tipo, porque se leen del mismo detalle del RCV) está en curso; no se consultó al SII y
      no vienen `Cafs`, `Fuente` ni anulados. Reintentable: sí, en 5 segundos.
    - `ERROR_FUENTE`: la fuente de emisiones no pudo responder; `Cafs`, `UltimoFolioAutorizado` y
      anulados sí vienen. Reintentable: sí, en 30 segundos.
    - `CODE_ERROR_CERTIFICATE_PERM`: el titular del certificado no es usuario autorizado de la empresa
      en la fuente. `Cafs` y `UltimoFolioAutorizado` no vienen; `MesesVentanaEfectiva` y
      `VentanaCubreTodosLosCaf` sí. Si el SII ya no deja ver el listado de CAF de la empresa, la
      consulta termina ahí: tampoco vienen `Fuente` ni anulados, `MesesVentanaEfectiva` y
      `MesesRecorridos` vienen en 0 y `VentanaCubreTodosLosCaf` nulo. Reintentable: no.
    - `CODE_ERROR_ENTERPRISE_IS_MYPYME`: la empresa factura con el sistema de facturación del SII y
      el SII no muestra su listado de CAF; es el mismo valor que `UltimoAnuladoEstado` da en ese
      caso. No vienen `Cafs`, `UltimoFolioAutorizado`, `Fuente` ni anulados; `MesesVentanaEfectiva`
      y `MesesRecorridos` vienen en 0. Reintentable: no.
    """
    UltimoFolioAutorizado: int | None
    """Solo con mesesVentana. El FolioFinal mas alto de Cafs. Informativo: NO usarlo como ultimoFolio de descargar,
    porque con ese valor la reobtencion nunca encuentra un CAF que devolver y siempre se timbra uno nuevo. Para
    recuperar un CAF perdido, usar reobtener o descargar con ultimoFolio = FolioInicial - 1 de ese CAF.
    """
    VentanaCubreTodosLosCaf: bool | None
    """Solo en el camino nuevo; nulo en `SIN_CAF` y `EN_CURSO`. true si se recorrió hasta el mes del CAF más antiguo.
    false si el máximo de la plataforma o el propio `mesesVentana` cortaron la búsqueda antes (repetir con más meses
    puede dar más, hasta el máximo), si alguna fecha de autorización no se pudo leer, o si el listado de CAF del SII no
    se pudo leer entero (una fila ilegible, o más páginas que las que se recorren): en esos dos últimos casos puede
    faltar un CAF en `Cafs` y en `UltimoFolioAutorizado`.
    """


class RestultadoFoliosAnulados(TypedDict, total=False):
    """Resultado de la consulta de rangos de folios anulados. El nombre del esquema conserva la grafía histórica
    («Restultado»), igual que RestultadoConsultaFolios y AnulacionMasivaRestultadoAnular.
    """

    Estado: str | None
    """Posibles estados: `OK`; `CODE_ERROR_ENTERPRISE_IS_MYPYME` (la empresa usa el sistema de facturación del SII y
    no es posible ver sus folios anulados); `CODE_ERROR_CERTIFICATE_PERM` (el titular del certificado no tiene permisos
    para ver los documentos emitidos). Una falla no controlada no llega en este campo: sale como HTTP 500 con el código
    `UKN`. La respuesta viaja con HTTP 200 aunque este campo traiga un `CODE_ERROR_*`, igual que en la consulta de uso
    de folios: un 200 no significa éxito; revise `Estado`.
    """
    Rangos: "list[RangoFolioAnulado] | None"
    """Rangos de folios anulados, uno por fila de la tabla del SII y en el orden en que el SII los envía. Lista vacía
    cuando la empresa no registra folios anulados para el documento, y también cuando `Estado` trae un error. Nunca
    viene nula.
    """
    Rut: str | None
    """RUT de la empresa consultada, normalizado con guion y digito verificador."""
    TipoDocumento: int
    """Tipo del documento DTE consultado."""


class ResultadoCafVencidos(TypedDict, total=False):
    """Resultado de la revisión de CAF vencidos: los CAF vencidos según la Res. Ex. SII N° 58/2017 que todavía tienen
    folios disponibles, que deben anularse.
    """

    Ambiente: int
    """Ambiente consultado en el SII: 0 homologación (certificación), 1 producción."""
    Completo: bool
    """De la cadena entera de llamadas encadenadas con `continuar`, no solo de esta respuesta: `true` solo en la
    última respuesta (la que trae `Continuar` nulo) y solo si ninguna respuesta de la cadena trajo `SinRevisar`. `false`
    mientras haya que seguir con `Continuar`, o si algo quedó sin revisar.
    """
    Continuar: str | None
    """El valor a enviar tal cual en el parámetro `continuar` de la llamada siguiente para seguir la revisión donde
    quedó. Es opaco: el cliente no lo interpreta ni lo arma. Nulo cuando la revisión terminó, con `Completo` en `true`
    o, si algo quedó en `SinRevisar`, en `false`.
    """
    Fecha: str | None
    """Fecha de Chile con la que se decidió qué CAF están vencidos, en formato yyyy-MM-dd."""
    PorAnular: "list[CafVencidoPorAnular] | None"
    """Los CAF vencidos que tienen folios disponibles, que deben anularse. Vacía si no hay ninguno; nunca es nula."""
    Resumen: "ResumenCafVencidos | None"
    """Los totales de esta respuesta. Cuentan solo lo revisado en esta llamada: si la revisión sigue con `Continuar`,
    el cliente suma los de cada llamada.
    """
    Rut: str | None
    """RUT de la empresa consultada, normalizado con guion y dígito verificador."""
    SinRevisar: "list[CafSinRevisar] | None"
    """Lo que no se pudo revisar en esta llamada, con el motivo. Vacía si se revisó todo; nunca es nula."""


class ResultadoDetalleFolios(TypedDict, total=False):
    """Resultado del detalle de folios: los tramos disponibles, utilizados y anulados de cada CAF que toca el rango
    consultado.
    """

    Cafs: "list[DetalleDeCaf] | None"
    """Los CAF que tocan el rango consultado, ordenados por su primer folio. Los conteos y los tramos de cada uno
    cubren solo la parte del CAF que cae en el rango.
    """
    FolioFinal: int
    """Último folio del rango consultado, incluido. Si no se pidió rango, el último folio del último CAF del tipo."""
    FolioInicial: int
    """Primer folio del rango consultado. Si no se pidió rango, el primer folio del primer CAF del tipo."""
    FoliosFueraDeCaf: "list[RangoFolio] | None"
    """Los tramos del rango consultado que no pertenecen a ningún CAF de la empresa para el tipo. Esos folios no se
    informan en ningún estado y no se pueden anular. Vacía si no se pidió rango.
    """
    Rut: str | None
    """RUT de la empresa consultada, normalizado con guion y dígito verificador."""
    TipoDocumento: int
    """Tipo del documento DTE consultado."""
    Totales: "ConteoDeFolios | None"
    """La suma de los conteos de todos los CAF de Cafs."""


class ResultadoEstadoFolios(TypedDict, total=False):
    """Estado de un rango de folios según el SII: cuántos el SII todavía no recibió ni anuló, cuántos ya no permite
    anular y cuántos se anularon. `Cantidad` = `Disponibles` + `Utilizados` + `Anulados`, siempre.
    """

    Anulados: int
    """Folios del rango anulados en el SII."""
    Cantidad: int
    """Folios del rango: `FolioFinal` - `FolioInicial` + 1."""
    Disponibles: int
    """Folios del rango que el SII todavía no recibió ni anuló: puede incluir folios que usted ya usó en documentos
    que aún no envió al SII. No use este número para decidir qué folios emitir: use su propio foliado.
    """
    FolioFinal: int
    """Último folio del rango consultado, incluido."""
    FolioInicial: int
    """Primer folio del rango consultado."""
    Rut: str | None
    """RUT de la empresa consultada, normalizado con guion y dígito verificador."""
    TipoDocumento: int
    """Tipo del documento DTE consultado."""
    Utilizados: int
    """Folios del rango que el SII ya no permite anular: en la práctica, los de documentos que el SII recibió. No
    viene del SII: se calcula como `Cantidad` - `Disponibles` - `Anulados`. El conteo de recibidos del SII no se usa
    porque no es confiable.
    """


class ResumenCafVencidos(TypedDict, total=False):
    """Los totales de una respuesta de CAF vencidos."""

    CafPorAnular: int
    """Cantidad de CAF vencidos con folios disponibles: las entradas de `PorAnular`."""
    CafVencidosRevisados: int
    """Cantidad de CAF vencidos revisados en esta llamada, tengan o no folios disponibles."""
    FoliosPorAnular: int
    """Suma de los folios disponibles de todos los CAF de `PorAnular`."""


class Servicio(TypedDict, total=False):
    """Datos del servicio."""

    Nombre: str | None
    """Nombre del servicio."""
    Precio: int
    """Precio del servicio."""


class SesionDePortabilidad(TypedDict, total=False):
    """Una sesión del widget de portabilidad, recién creada. Las claves vienen siempre en el orden de esta tabla. Los
    ejemplos de la referencia muestran las claves ordenadas alfabéticamente: el orden real es el de esta tabla.
    """

    client_secret: str
    """El secreto de la sesión: `ws_`, el `id` de la sesión, `_` y 43 caracteres (`ws_<id>_<43 caracteres>`). Una
    sesión de prueba (`prueba` en `true`) lo lleva con el prefijo `wst_` en vez de `ws_`: el prefijo dice el modo a
    simple vista. Ni el prefijo ni el `id` son secretos; lo que autoriza es el texto entero. Se entrega **una sola
    vez**, en esta respuesta: la API guarda solo un resumen y no puede volver a mostrarlo. Páselo al widget en el
    navegador y no lo guarde ni lo registre en su servidor; si lo pierde, cree otra sesión.
    """
    escenario: str | None
    """El escenario que recorre la sesión de prueba: el que mandó en `escenario`, o, si no mandó ninguno, el que la
    empresa ya venía recorriendo en sus sesiones de prueba (`camino_feliz` si es la primera). `null` en una sesión real.
    Agregado en la 1.15.0, al final: las claves anteriores no se movieron.
    """
    expira: str
    """Cuándo vence la sesión, 60 minutos después de crearla: `yyyy-MM-ddTHH:mm:ss` con el desfase horario de Chile,
    `-03:00` o `-04:00` según la época del año. Desde ese instante el `client_secret` ya no sirve.
    """
    id: str
    """Identificador público de la sesión: 32 caracteres hexadecimales en minúscula. No es secreto y no autoriza nada
    por sí solo.
    """
    prueba: bool
    """El valor de `prueba` del pedido."""


class SolicitudCertificado(TypedDict, total=False):
    """Solicitud de certificado."""

    Empresa: "Empresa | None"
    """Datos de la empresa."""
    Subscriptor: "Subscriptor | None"
    """Datos del representante legal."""


class Subscriptor(TypedDict, total=False):
    """Datos del subscriptor"""

    ApeMaterno: str | None
    """Apellido materno."""
    ApePaterno: str
    """Apellido paterno."""
    Ciudad: str
    """Ciudad."""
    Comuna: str
    """Comuna."""
    CopiaCedula: str
    """Fotocopia de la cédula de identidad, en PDF codificado en base64, de hasta 2 MB."""
    Correo: str
    """Correo electrónico."""
    Direccion: str
    """Direccion."""
    Nombre: str
    """Nombre del titular."""
    Region: str
    """Región, con el nombre exacto de la lista de la API: la comparación es literal y casi todos los nombres
    terminan en un espacio (p. ej. «METROPOLITANA DE SANTIAGO »).
    """
    Rut: str
    """Cedula de identidad (RUT)."""
    Serie: str
    """Número de serie de la cédula de identidad o número de documento."""
    Telefono: str
    """Telefono."""


class Sucursal(TypedDict, total=False):
    """Información de la sucursal."""

    Codigo: str | None
    """Codigo de la sucursal."""
    Direccion: str | None
    """Dirección."""
    TipoDireccion: str | None
    """Tipo de dirección."""
