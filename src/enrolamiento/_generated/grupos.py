# Generado por tools/generate.py desde contract/catalog.json. No editar.
"""Los grupos de operaciones del cliente, uno por `x-sdk-group` del contrato (guía 1).

Cada método recibe los parámetros del contrato como argumentos con nombre y `opciones` (las de la llamada), y devuelve
la respuesta decodificada: `dict` o `list` crudos, que se leen con `.get()`.
"""

from __future__ import annotations

from typing import Unpack, cast

from enrolamiento._generated.opciones import Ejecutor, OpcionesDeLlamada
from enrolamiento._generated.operaciones import OPERACIONES
from enrolamiento._generated.tipos import (
    AnulacionMasivaRestultadoAnular,
    CafAnulacionMasivaAnularParams,
    CafAnulacionMasivaListarParams,
    CafAnuladosParams,
    CafAnularParams,
    CafConsultaParams,
    CafDescargarParams,
    CafDetalleFoliosParams,
    CafDetalleFoliosTodosParams,
    CafEstadoFoliosParams,
    CafListarParams,
    CafOlvidarMemoriaParams,
    CafReobtenerParams,
    CafVencidosParams,
    Certificacion,
    CertificacionesV1ActualizarCasillasIntercambioParams,
    CertificacionesV1ActualizarParams,
    CertificacionesV1BuscarParams,
    CertificacionesV1ConsultarParams,
    CertificacionesV1CrearParams,
    CertificacionesV1DeclararCumplimientoParams,
    CertificacionesV1IniciarParams,
    CertificacionesV1ReiniciarParams,
    CertificacionesV1StatsParams,
    CertificacionesV2ActualizarParams,
    CertificacionesV2CrearParams,
    CertificacionesV2IniciarParams,
    CertificadosDescargarECertParams,
    CertificadosSolicitarParams,
    CertificadosValidarParams,
    ConsultaMasivaRestultadoListar,
    DescargaDeRespaldo,
    EmpresaInfo,
    EmpresasDatosParams,
    EmpresasPermisosParams,
    Estadisticas,
    EstadoDePortabilidad,
    ListaDeRespaldos,
    PortabilidadEstadoParams,
    PortabilidadSesionesParams,
    Respaldo,
    RespaldosConsultarParams,
    RespaldosDescargarParams,
    RespaldosListarParams,
    RestultadoConsultaFolios,
    RestultadoFoliosAnulados,
    ResultadoCafVencidos,
    ResultadoDetalleFolios,
    ResultadoEstadoFolios,
    SesionDePortabilidad,
)


class Caf:
    """Las operaciones de `cliente.caf`.

    La crea el cliente: úsela desde él (`cliente.caf`), no la cree usted.
    """

    __slots__ = ("_ejecutor",)

    _ejecutor: Ejecutor

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor

    def anulacion_masiva_anular(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafAnulacionMasivaAnularParams],
    ) -> AnulacionMasivaRestultadoAnular | None:
        """Anular folios emitidos de forma masiva para un CAF.

        **Irreversible.** No se puede deshacer: revise los parámetros antes de llamar.

        Operación `caf_v1_anulacion_masiva_anular` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Es **irreversible** en los dos ambientes: con `ambiente=0`
                anula en el SII de certificación. Un valor que no es un número (por ejemplo `prod`) no da error: la
                operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación. En caf_v1_reobtener, ese mismo número corre en producción: use 0 o 1 en las dos.
            consultar_sii: Con `forzar` (sin distinguir mayúsculas) la API no contesta de memoria un rechazo del SII: le
                vuelve a preguntar, y lo que conteste reemplaza lo recordado. Se atiende uno por minuto para la misma
                combinación de usuario de la API, ambiente, RUT, tipo de documento y operación (`descargar` y la
                anulación masiva cuentan por separado); el siguiente dentro del minuto usa la memoria. Solo tiene efecto
                con la memoria de rechazos activa para el cliente (ver `X-Respuesta-De-Memoria`).
            folioFinal (requerido): Folio final del CAF
            folioInicial (requerido): Folio inicial del CAF
            mensaje: Mensaje de annulacion. (por defecto: ANTIGUOS)
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_anulacion_masiva_anular"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("AnulacionMasivaRestultadoAnular | None", respuesta)

    def anulacion_masiva_listar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafAnulacionMasivaListarParams],
    ) -> ConsultaMasivaRestultadoListar | None:
        """Consultar el listado de folios emitidos para anulación masiva.

        Operación `caf_v1_anulacion_masiva_listar` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación. En caf_v1_reobtener, ese mismo número corre en producción: use 0 o 1 en las dos.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_anulacion_masiva_listar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("ConsultaMasivaRestultadoListar | None", respuesta)

    def anulados(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafAnuladosParams],
    ) -> RestultadoFoliosAnulados | None:
        """Consultar los rangos de folios anulados para el tipo de documento.

        Operación `caf_v1_anulados` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_anulados"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("RestultadoFoliosAnulados | None", respuesta)

    def anular(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafAnularParams],
    ) -> bool | None:
        """Anular un rango de folios en el SII.

        **Irreversible.** No se puede deshacer: revise los parámetros antes de llamar.

        Operación `caf_v1_anular` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 tampoco da error y también
                corre en producción.
            cafFinal: Opcional; se envía junto con `cafInicial`. Folio final del CAF que contiene el rango a anular: el
                `FolioFinal` de ese CAF en caf_v1_listar. Las mismas reglas que `cafInicial`.
            cafInicial: Opcional; se envía junto con `cafFinal`. Folio inicial del CAF que contiene el rango a anular:
                el `FolioInicial` de ese CAF en caf_v1_listar. Si no se envía ninguno de los dos, el CAF que se le
                declara al SII es el mismo rango a anular (`inicio` a `fin`), como siempre. Si se envía uno solo, si
                viene repetido, si no es un entero mayor o igual a 1 (`abc`, vacío, `1.5`, `0`) o si el rango a anular
                no cabe en el CAF, responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado ni el SII.
            fin (requerido): Último folio a anular, incluido. Con `cafInicial` y `cafFinal`, no puede ser mayor que
                `cafFinal`.
            inicio (requerido): Primer folio a anular. Con `cafInicial` y `cafFinal`, no puede ser menor que
                `cafInicial` ni mayor que `fin`.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_anular"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)

    def consulta(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafConsultaParams],
    ) -> RestultadoConsultaFolios | None:
        """Consultar el último folio emitido para el tipo de documento.

        Operación `caf_v1_consulta` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación.
            mesesVentana: Meses hacia atrás a buscar la última emisión, de 1 a 60. Sin él, la consulta mira los últimos
                6 meses como siempre. Con él, y si el cliente tiene habilitada la ventana extendida, la búsqueda se
                ancla en los CAF autorizados y la respuesta trae los campos adicionales; si no la tiene habilitada, se
                ignora y la respuesta no trae `MesesVentanaEfectiva`. Un valor fuera de 1 a 60 da
                `PARAMETRO_FUERA_DE_RANGO`, esté o no habilitada.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_consulta"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("RestultadoConsultaFolios | None", respuesta)

    def descargar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafDescargarParams],
    ) -> str | None:
        """Descargar un CAF desde el SII.

        Operación `caf_v1_descargar` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 tampoco da error y también
                corre en producción.
            cantidad (requerido): Cantidad de folios a descargar.
            consultar_sii: Con `forzar` (sin distinguir mayúsculas) la API no contesta de memoria un rechazo del SII: le
                vuelve a preguntar, y lo que conteste reemplaza lo recordado. Se atiende uno por minuto para la misma
                combinación de usuario de la API, ambiente, RUT, tipo de documento y operación (`descargar` y la
                anulación masiva cuentan por separado); el siguiente dentro del minuto usa la memoria. Solo tiene efecto
                con la memoria de rechazos activa para el cliente (ver `X-Respuesta-De-Memoria`). Nunca salta la entrega
                de un CAF ya timbrado (el replay de un OK).
            descargarCafAntiguos: Si se desea descargar CAF con más de 3 meses de antigüedad. Por omisión solo se
                devuelven CAF recientes.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE.
            ultimoFolio: Último folio generado por el SII. (El sistema devolverá un CAF que comience mínimo en
                {ultimoFolio}+1)

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_descargar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("str | None", respuesta)

    def detalle_folios(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafDetalleFoliosParams],
    ) -> ResultadoDetalleFolios | None:
        """Consultar en el SII, CAF por CAF, los tramos de folios disponibles, utilizados y anulados de un rango.

        Operación `caf_v1_detalle_folios` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación. En caf_v1_reobtener, ese mismo número corre en producción: use 0 o 1.
            folioFinal (requerido): Último folio del rango, incluido: un entero mayor o igual a 1, no menor que
                `folioInicial`. Un valor menor que 1, o menor que `folioInicial`, responde `PARAMETRO_FUERA_DE_RANGO`
                sin tocar el certificado ni el SII.
            folioInicial (requerido): Primer folio del rango: un entero mayor o igual a 1, no mayor que `folioFinal`.
                Puede caer en cualquier CAF, entre dos CAF o fuera de todos. Un valor menor que 1, o mayor que
                `folioFinal`, responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado ni el SII.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39
                y 41 boletas, 56 nota de débito, 61 nota de crédito, entre otros. Todos se admiten, en los dos
                ambientes. En boletas el tope por consulta es de 50.000 folios: consulte CAF por CAF.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_detalle_folios"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("ResultadoDetalleFolios | None", respuesta)

    def detalle_folios_todos(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafDetalleFoliosTodosParams],
    ) -> ResultadoDetalleFolios | None:
        """Consultar en el SII, CAF por CAF, los tramos de folios disponibles, utilizados y anulados de todos los CAF
        de un tipo.

        Operación `caf_v1_detalle_folios_todos` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación. En caf_v1_reobtener, ese mismo número corre en producción: use 0 o 1.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39
                y 41 boletas, 56 nota de débito, 61 nota de crédito, entre otros. Todos se admiten, en los dos
                ambientes. En boletas el tope por consulta es de 50.000 folios: consulte CAF por CAF.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_detalle_folios_todos"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("ResultadoDetalleFolios | None", respuesta)

    def estado_folios(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafEstadoFoliosParams],
    ) -> ResultadoEstadoFolios | None:
        """Consultar en el SII el estado de un rango de folios: disponibles, utilizados y anulados.

        Operación `caf_v1_estado_folios` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación. En caf_v1_reobtener, ese mismo número corre en producción: use 0 o 1 en las dos.
            folioFinal (requerido): Último folio del rango, incluido: un entero mayor o igual a 1, no menor que
                `folioInicial`, y del mismo CAF de caf_v1_listar. Un valor menor que 1, o menor que `folioInicial`,
                responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado ni el SII.
            folioInicial (requerido): Primer folio del rango: un entero mayor o igual a 1, no mayor que `folioFinal`.
                Tome el `FolioInicial` de un CAF de caf_v1_listar, o un folio dentro de ese CAF. Un valor menor que 1, o
                mayor que `folioFinal`, responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado ni el SII.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39
                y 41 boletas, 56 nota de débito, 61 nota de crédito, entre otros. 39 y 41 solo en certificación
                (`ambiente=0`).

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_estado_folios"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("ResultadoEstadoFolios | None", respuesta)

    def listar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafListarParams],
    ) -> ConsultaMasivaRestultadoListar | None:
        """Listar los CAF que el SII tiene autorizados para la empresa y el tipo de documento, en el ambiente pedido.

        Operación `caf_v1_listar` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación. En caf_v1_reobtener, ese mismo número corre en producción: use 0 o 1 en las dos.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39
                y 41 boletas, 56 nota de débito, 61 nota de crédito, entre otros.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_listar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("ConsultaMasivaRestultadoListar | None", respuesta)

    def olvidar_memoria(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafOlvidarMemoriaParams],
    ) -> int | None:
        """Olvidar la memoria de rechazos del SII de una empresa. Solo para operaciones.

        Operación `caf_v1_memoria` del contrato.

        Parámetros:
            rut (requerido): RUT de la empresa.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_memoria"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("int | None", respuesta)

    def reobtener(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafReobtenerParams],
    ) -> str | None:
        """Reobtener un CAF ya timbrado desde el SII: el último o, con folioInicial, el que empieza en ese folio.

        Operación `caf_v1_reobtener` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 tampoco da error y también
                corre en producción. En caf_v1_listar y caf_v1_estado_folios, en cambio, ese mismo número corre en
                homologación: use 0 o 1.
            descargarCafAntiguos: Si se desea descargar CAF con más de 3 meses de antigüedad. Por omisión solo se
                devuelven CAF recientes. Sin `folioInicial`, la API recorre los CAF de la primera página del listado de
                reobtención del SII, del más nuevo al más antiguo: si ninguno tiene menos de 3 meses (por la fecha con
                que el SII lo lista), la respuesta es `UNKNOWN_ERROR_CAF` con «Error desconocido descargando el CAF.»:
                repita con `descargarCafAntiguos=true` o pida el CAF con `folioInicial`. Con `folioInicial` este
                parámetro no se usa.
            folioInicial: Opcional. Folio inicial del CAF a reobtener: un número entero mayor o igual a 1, el
                `FolioInicial` de un CAF de caf_v1_listar. Sin él se reobtiene el último CAF, como siempre. Con él se
                reobtiene el CAF que empieza en ese folio, sin el filtro de 3 meses de `descargarCafAntiguos`, que no se
                usa. El CAF se busca solo en la primera página del listado de reobtención del SII, que no es la fuente
                de caf_v1_listar: un CAF que caf_v1_listar muestra puede no estar en esa primera página (los más
                antiguos), y entonces la respuesta es `CAF_NO_ENCONTRADO` aunque el CAF exista. Hoy la API no tiene cómo
                reobtener ese CAF. Un valor que no es un entero mayor o igual a 1 (`abc`, vacío, `1.5`, `0`, uno mayor
                que 2147483647), o el parámetro repetido, responde `PARAMETRO_FUERA_DE_RANGO` sin tocar el certificado
                ni el SII. Pase el mismo `ambiente` explícito, 0 o 1, que usó en caf_v1_listar: con otro número las dos
                operaciones no corren en el mismo ambiente. Y a diferencia de caf_v1_listar, el certificado se valida en
                producción aunque pida `ambiente=0`.
            rut (requerido): RUT de la empresa.
            tipoDocumento (requerido): Tipo del documento DTE, con el código del SII: 33 factura, 34 factura exenta, 39
                y 41 boletas, 56 nota de débito, 61 nota de crédito, entre otros.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_reobtener"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("str | None", respuesta)

    def vencidos(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CafVencidosParams],
    ) -> ResultadoCafVencidos | None:
        """Revisar en el SII qué CAF vencidos de la empresa todavía tienen folios disponibles, que hay que anular.

        Operación `caf_v1_vencidos` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 no da error y corre en
                homologación. En caf_v1_reobtener, ese mismo número corre en producción: use 0 o 1.
            continuar: El valor de `Continuar` de la respuesta anterior, tal cual, para seguir la revisión donde quedó.
                Sin él, o vacío, la revisión empieza desde el principio. Es opaco: no lo arme ni lo modifique. Solo se
                valida su forma: un valor que no tiene la forma de los que devuelve la API responde
                `PARAMETRO_FUERA_DE_RANGO`, antes de validar el certificado; uno armado a mano, o de otro RUT o
                ambiente, se acepta y puede saltear parte de la revisión. Envíe exactamente el que devolvió la respuesta
                anterior para el mismo RUT y ambiente.
            rut (requerido): RUT de la empresa.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["caf_v1_vencidos"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("ResultadoCafVencidos | None", respuesta)


class Certificaciones:
    """Las operaciones de `cliente.certificaciones`.

    La crea el cliente: úsela desde él (`cliente.certificaciones`), no la cree usted.
    """

    __slots__ = ("_ejecutor", "_grupo_v1", "_grupo_v2")

    _ejecutor: Ejecutor
    _grupo_v1: CertificacionesV1
    _grupo_v2: CertificacionesV2

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor
        self._grupo_v1 = CertificacionesV1(ejecutor)
        self._grupo_v2 = CertificacionesV2(ejecutor)

    @property
    def v1(self) -> CertificacionesV1:
        """Las operaciones de `cliente.certificaciones.v1`."""
        return self._grupo_v1

    @property
    def v2(self) -> CertificacionesV2:
        """Las operaciones de `cliente.certificaciones.v2`."""
        return self._grupo_v2


class CertificacionesV1:
    """Las operaciones de `cliente.certificaciones.v1`.

    La crea el cliente: úsela desde él (`cliente.certificaciones.v1`), no la cree usted.
    """

    __slots__ = ("_ejecutor",)

    _ejecutor: Ejecutor

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor

    def actualizar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1ActualizarParams],
    ) -> bool | None:
        """Actualizar los datos de una certificación.

        Operación `certificaciones_v1_actualizar` del contrato.

        Parámetros:
            Certificado: Actualizar los datos del certificado. (v2+)
            Direccion: Direccion
            DireccionRegional: Direccion regional
            Giro: Giro comercial
            Productos: Listado de productos. (nombre;precio)
            RazonSocial: Razon social
            Referencia: Referencia
            Servicios: Listado de servicios. (nombre;precio)
            Sets: Sets a certificar.
            rut (requerido): RUT de la empresa

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_actualizar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)

    def actualizar_casillas_intercambio(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1ActualizarCasillasIntercambioParams],
    ) -> bool | None:
        """Actualiza casillas de intercambio en el SII para la empresa en el ambiente de producción.

        Operación `certificaciones_v1_actualizar_casillas_intercambio` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. Si se omite, opera en
                **producción**: páselo siempre explícito. Un valor que no es un número (por ejemplo `prod`) no da error:
                la operación corre en producción, el default. Un número distinto de 0 y 1 tampoco da error y también
                corre en producción.
            correoContactoEmpresa (requerido): Correo de contacto entre empresas. Obligatorio: si falta en la query
                string, la API responde 404 (no 400), antes de validar la credencial.
            correoContactoSii (requerido): Correo de contacto con el SII. Obligatorio: si falta en la query string, la
                API responde 404 (no 400), antes de validar la credencial.
            rut (requerido): RUT de la empresa.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_actualizar_casillas_intercambio"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)

    def buscar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1BuscarParams],
    ) -> list[Certificacion] | None:
        """Buscar certificación, especificando un set de filtros.

        Operación `certificaciones_v1_buscar` del contrato.

        Parámetros:
            Estado: Nombre o número de `EstadoCertificacion` (Creada, EnProgreso, Completada, Error), sensible a
                mayúsculas; inválido → 500 del framework. Se aplica **después de paginar**.
            Estapa: Nombre o número de `EtapaCertificacion` (VerificacionSII, IngresoDatos, ConfiguracionSII,
                DeclaracionFinal, Completada), sensible a mayúsculas; inválido → 500 del framework. **Así se llama**:
                `Etapa` se ignora sin aviso. Se aplica **después de paginar**.
            Fecha: `aaaammdd-aaaammdd`: certificaciones con algún cambio de estado en el rango. Sin fin, hasta ahora. El
                fin cuenta desde las 00:00 de ese día, así que el día final queda prácticamente afuera. Se aplica antes
                de paginar. Formato inválido → 500 del framework.
            PasoEnSII: Nombre o número de `PasoCertificacion` (Ninguno, Postulacion, Prueba, Simulacion, Intercambio,
                MuestrasImpresas), sensible a mayúsculas; inválido → 500 del framework. Se aplica **después de
                paginar**.
            RUT: RUT de la empresa, comparado tal cual, sin normalizar: sin puntos, con guion y la K en mayúscula. Se
                aplica antes de paginar.
            cantidadPorPagina (requerido): Filas por página. La API no impone tope; se recomienda no pasar de 100.
            pagina (requerido): Página, desde 1. Menor que 1 produce un 500.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_buscar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("list[Certificacion] | None", respuesta)

    def consultar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1ConsultarParams],
    ) -> Certificacion | None:
        """Obtener los datos de una certificación, dado el RUT de la empresa.

        Operación `certificaciones_v1_consultar` del contrato.

        Parámetros:
            rut (requerido): RUT de la empresa

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_consultar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("Certificacion | None", respuesta)

    def crear(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1CrearParams],
    ) -> Certificacion | None:
        """Crear una nueva certificación.

        Operación `certificaciones_v1_crear` del contrato.

        Parámetros:
            CertData: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Sets: Listado de sets a certificar.
            TodosSets: Certificar todos los sets posibles según el SII. Si es `true`, `Sets` se ignora.
            rut (requerido): RUT de la empresa

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_crear"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("Certificacion | None", respuesta)

    def declarar_cumplimiento(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1DeclararCumplimientoParams],
    ) -> bool | None:
        """Declarar cumplimiento a la certificación en curso.

        Operación `certificaciones_v1_declarar_cumplimiento` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            correoContactoEmpresa: Correo de contacto entre empresas. (opcional)
            correoContactoSii: Correo de contacto SII. (opcional)
            rut (requerido): RUT de la empresa.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_declarar_cumplimiento"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)

    def iniciar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1IniciarParams],
    ) -> bool | None:
        """Iniciar el proceso de certificación.

        Operación `certificaciones_v1_iniciar` del contrato.

        Parámetros:
            Certificado: Actualizar los datos del certificado. (v2+)
            Direccion: Direccion
            DireccionRegional: Direccion regional
            Giro: Giro comercial
            Productos: Listado de productos. (nombre;precio)
            RazonSocial: Razon social
            Referencia: Referencia
            Servicios: Listado de servicios. (nombre;precio)
            Sets: Sets a certificar.
            rut (requerido): RUT de la empresa

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_iniciar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)

    def reiniciar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1ReiniciarParams],
    ) -> bool | None:
        """Reinicia la certificación, eliminando todos los datos generados para la misma.

        Operación `certificaciones_v1_reiniciar` del contrato.

        Parámetros:
            Certificado: Actualizar los datos del certificado. (v2+)
            Direccion: Direccion
            DireccionRegional: Direccion regional
            Giro: Giro comercial
            Motivo: Motivo por el cual se reinicia la certificación.
            Paso.
            Productos: Listado de productos. (nombre;precio)
            RazonSocial: Razon social
            Referencia: Referencia
            Servicios: Listado de servicios. (nombre;precio)
            Sets: Sets a certificar.
            rut (requerido): RUT de la empresa.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_reiniciar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)

    def stats(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV1StatsParams],
    ) -> Estadisticas | None:
        """Muestra estadísticas de las certificaciones.

        Operación `certificaciones_v1_stats` del contrato.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v1_stats"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("Estadisticas | None", respuesta)


class CertificacionesV2:
    """Las operaciones de `cliente.certificaciones.v2`.

    La crea el cliente: úsela desde él (`cliente.certificaciones.v2`), no la cree usted.
    """

    __slots__ = ("_ejecutor",)

    _ejecutor: Ejecutor

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor

    def actualizar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV2ActualizarParams],
    ) -> bool | None:
        """Actualizar los datos de una certificación.

        Operación `certificaciones_v2_actualizar` del contrato.

        Parámetros:
            Certificado: Actualizar los datos del certificado. (v2+)
            Direccion: Direccion
            DireccionRegional: Direccion regional
            Giro: Giro comercial
            Productos: Listado de productos. (nombre;precio)
            RazonSocial: Razon social
            Referencia: Referencia
            Servicios: Listado de servicios. (nombre;precio)
            Sets: Sets a certificar.
            rut (requerido): RUT de la empresa

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v2_actualizar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)

    def crear(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV2CrearParams],
    ) -> Certificacion | None:
        """Crear una nueva certificación.

        Operación `certificaciones_v2_crear` del contrato.

        Parámetros:
            CertData: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Sets: Listado de sets a certificar.
            TodosSets: Certificar todos los sets posibles según el SII. Si es `true`, `Sets` se ignora.
            rut (requerido): RUT de la empresa

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v2_crear"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("Certificacion | None", respuesta)

    def iniciar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificacionesV2IniciarParams],
    ) -> bool | None:
        """Iniciar el proceso de certificación.

        Operación `certificaciones_v2_iniciar` del contrato.

        Parámetros:
            Certificado: Actualizar los datos del certificado. (v2+)
            Direccion: Direccion
            DireccionRegional: Direccion regional
            Giro: Giro comercial
            Productos: Listado de productos. (nombre;precio)
            RazonSocial: Razon social
            Referencia: Referencia
            Servicios: Listado de servicios. (nombre;precio)
            Sets: Sets a certificar.
            rut (requerido): RUT de la empresa

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificaciones_v2_iniciar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)


class Certificados:
    """Las operaciones de `cliente.certificados`.

    La crea el cliente: úsela desde él (`cliente.certificados`), no la cree usted.
    """

    __slots__ = ("_ejecutor",)

    _ejecutor: Ejecutor

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor

    def descargar_e_cert(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificadosDescargarECertParams],
    ) -> str | None:
        """Descargar un certificado desde E-Cert.

        Operación `certificados_v1_descargar_e_cert` del contrato.

        Parámetros:
            Contrasenna: Contraseña de la cuenta en E-Cert. Dato sensible: no se registra en logs del integrador.
            ContrasennaPfx: Contraseña con la que E-Cert protege el PFX descargado. Dato sensible: no se registra en
                logs del integrador.
            Usuario: Usuario que viene en el correo de E-cert de descarga.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificados_v1_descargar_e_cert"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("str | None", respuesta)

    def solicitar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificadosSolicitarParams],
    ) -> str | None:
        """Solicita un certificado.

        Operación `certificados_v1_solicitar` del contrato.

        Parámetros:
            Empresa: Datos de la empresa.
            Subscriptor: Datos del representante legal.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificados_v1_solicitar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("str | None", respuesta)

    def validar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[CertificadosValidarParams],
    ) -> bool | None:
        """Valida que el certificado tenga permisos para la empresa.

        Operación `certificados_v1_validar` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            actualizar: Actualiza los permisos, si el certificado es admin, pero no tiene los permisos, (enviar,
                consultar, obtener, firmar, anular). Por defecto no se actualiza, solo se consulta. Pasar \"true\" para
                actualizar. Solo se acepta con ambiente Homologacion: con Produccion responde DATOS_INVALIDOS.
            ambiente: Ambiente del SII contra el que se valida el certificado: 0 = Homologación (certificación), 1 =
                Producción. Si se omite, valida en **producción**: páselo siempre explícito. Un certificado habilitado
                solo en uno de los dos ambientes queda rechazado al validar contra el otro. Con `actualizar=true` solo
                se acepta 0: con producción responde `DATOS_INVALIDOS`. Un valor que no es un número (por ejemplo
                `prod`) no da error: valida en producción, el default. Un número distinto de 0 y 1 no da error y valida
                en homologación.
            rut (requerido): RUT de la empresa.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["certificados_v1_validar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)


class Empresas:
    """Las operaciones de `cliente.empresas`.

    La crea el cliente: úsela desde él (`cliente.empresas`), no la cree usted.
    """

    __slots__ = ("_ejecutor",)

    _ejecutor: Ejecutor

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor

    def datos(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[EmpresasDatosParams],
    ) -> EmpresaInfo | None:
        """Obtiene la información de la empresa.

        Operación `empresas_v1_datos` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            representantes: Si es \"true\", agrega los representantes legales vigentes y su forma de actuación, leídos
                de Mi SII (producción). Suma dos consultas al SII, por eso no se incluyen por defecto: sin el parámetro,
                RepresentantesLegales y FormaActuacionRepresentantes vienen en null.
            rut (requerido): RUT de la empresa.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["empresas_v1_datos"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("EmpresaInfo | None", respuesta)

    def permisos(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[EmpresasPermisosParams],
    ) -> bool | None:
        """Actualiza el usuario con RUT {rutUsuario} con permisos en el SII para la empresa con RUT {rutEmpresa}.

        Operación `empresas_v1_permisos` del contrato.

        Parámetros:
            Contrasenna: Contraseña del PFX, en claro o cifrada con la clave de cifrado del perfil del cliente. Dato
                sensible: no se registra en logs del integrador.
            Data: PFX del certificado, en base64. Dato sensible: no se registra en logs del integrador.
            ambiente: Ambiente del SII: 0 = Homologación (certificación), 1 = Producción. El segmento es opcional en la
                API: si se omite, opera en **producción**. Páselo siempre explícito. Un valor que no es un número (por
                ejemplo `prod`) no da error: la operación corre en producción, el default. Un número distinto de 0 y 1
                no da error y corre en homologación.
            rutEmpresa (requerido): RUT de la empresa.
            rutUsuario (requerido): RUT del usuario.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["empresas_v1_permisos"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("bool | None", respuesta)


class Portabilidad:
    """Las operaciones de `cliente.portabilidad`.

    La crea el cliente: úsela desde él (`cliente.portabilidad`), no la cree usted.
    """

    __slots__ = ("_ejecutor",)

    _ejecutor: Ejecutor

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor

    def estado(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[PortabilidadEstadoParams],
    ) -> EstadoDePortabilidad | None:
        """Consultar el estado de la portabilidad de una empresa.

        Operación `portabilidad_v1_estado` del contrato.

        Parámetros:
            rut: Obligatorio. El RUT de la empresa, con o sin puntos y con guion y dígito verificador (`11111111-1` o
                `11.111.111-1`, `k` en minúscula o mayúscula). Sin él, o con un RUT inválido, la respuesta es el 500
                `ERROR_GENERAL`.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["portabilidad_v1_estado"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("EstadoDePortabilidad | None", respuesta)

    def sesiones(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[PortabilidadSesionesParams],
    ) -> SesionDePortabilidad | None:
        """Crear una sesión del widget de portabilidad para una empresa.

        Operación `portabilidad_v1_sesiones` del contrato.

        Parámetros:
            email: Correo de notificaciones del usuario final. Opcional.
            escenario: Solo con `prueba` en `true`: el guion que recorre la sesión de prueba. Con `escenario`, el guion
                de la empresa empieza de cero; sin él, sigue donde iba (`camino_feliz` si es la primera). Si no quiere
                elegir uno, omítalo o mande `null`.
            prueba: true para una sesión de prueba. Por omisión, false.
            referencia_externa: Su identificador del usuario o del trámite, de hasta 100 caracteres. Opcional.
            rut (requerido): RUT de la empresa, con o sin puntos y con guion. Es el único RUT que la sesión puede leer.
            url_retorno: URL https a la que vuelve el usuario al terminar. Opcional.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["portabilidad_v1_sesiones"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("SesionDePortabilidad | None", respuesta)


class Respaldos:
    """Las operaciones de `cliente.respaldos`.

    La crea el cliente: úsela desde él (`cliente.respaldos`), no la cree usted.
    """

    __slots__ = ("_ejecutor",)

    _ejecutor: Ejecutor

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._ejecutor = ejecutor

    def consultar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[RespaldosConsultarParams],
    ) -> Respaldo | None:
        """Consultar el estado de un respaldo MiPyme.

        Operación `respaldos_v1_consultar` del contrato.

        Parámetros:
            id (requerido): Identificador del respaldo: 32 caracteres hexadecimales en minúscula, el `id` del listado o
                el que va en la `url` del aviso.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["respaldos_v1_consultar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("Respaldo | None", respuesta)

    def descargar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[RespaldosDescargarParams],
    ) -> DescargaDeRespaldo | None:
        """Descargar el archivo .zip de un respaldo MiPyme.

        Operación `respaldos_v1_descargar` del contrato.

        Parámetros:
            id (requerido): Identificador del respaldo, el `id` del listado o el que va en la `url` del aviso.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["respaldos_v1_descargar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("DescargaDeRespaldo | None", respuesta)

    def listar(
        self,
        *,
        opciones: OpcionesDeLlamada | None = None,
        **params: Unpack[RespaldosListarParams],
    ) -> ListaDeRespaldos | None:
        """Listar los respaldos MiPyme de una empresa.

        Operación `respaldos_v1_listar` del contrato.

        Parámetros:
            rut: RUT de la empresa, con o sin puntos y con guion (`11111111-1` o `11.111.111-1`). Sin guion, la API lo
                pone antes del último carácter: `111111111` se lee `11111111-1`.

        Lanza ErrorDeConfiguracion sin enviar nada si los parámetros, las opciones o las credenciales no sirven;
        ErrorDeApi o ErrorDeConexion si el pedido falla, tras los reintentos.
        """
        operacion = OPERACIONES["respaldos_v1_listar"]
        respuesta = self._ejecutor.ejecutar(operacion, params, opciones)
        return cast("ListaDeRespaldos | None", respuesta)


class GruposDelCliente:
    """Los grupos del primer nivel de ClienteEnrolamiento, de solo lectura.

    ClienteEnrolamiento hereda de esta clase y llama a `GruposDelCliente.__init__` una vez, en su
    constructor.
    """

    __slots__ = (
        "_grupo_caf",
        "_grupo_certificaciones",
        "_grupo_certificados",
        "_grupo_empresas",
        "_grupo_portabilidad",
        "_grupo_respaldos",
    )

    _grupo_caf: Caf
    _grupo_certificaciones: Certificaciones
    _grupo_certificados: Certificados
    _grupo_empresas: Empresas
    _grupo_portabilidad: Portabilidad
    _grupo_respaldos: Respaldos

    def __init__(self, ejecutor: Ejecutor) -> None:
        self._grupo_caf = Caf(ejecutor)
        self._grupo_certificaciones = Certificaciones(ejecutor)
        self._grupo_certificados = Certificados(ejecutor)
        self._grupo_empresas = Empresas(ejecutor)
        self._grupo_portabilidad = Portabilidad(ejecutor)
        self._grupo_respaldos = Respaldos(ejecutor)

    @property
    def caf(self) -> Caf:
        """Las operaciones de `cliente.caf`."""
        return self._grupo_caf

    @property
    def certificaciones(self) -> Certificaciones:
        """Las operaciones de `cliente.certificaciones`."""
        return self._grupo_certificaciones

    @property
    def certificados(self) -> Certificados:
        """Las operaciones de `cliente.certificados`."""
        return self._grupo_certificados

    @property
    def empresas(self) -> Empresas:
        """Las operaciones de `cliente.empresas`."""
        return self._grupo_empresas

    @property
    def portabilidad(self) -> Portabilidad:
        """Las operaciones de `cliente.portabilidad`."""
        return self._grupo_portabilidad

    @property
    def respaldos(self) -> Respaldos:
        """Las operaciones de `cliente.respaldos`."""
        return self._grupo_respaldos
