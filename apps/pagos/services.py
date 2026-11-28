# Módulo de Pagos y Facturación 

from abc import ABC, abstractmethod
from decimal import Decimal
from .models import Comprobante, Pago

# Define el contrato obligatorio que todas las pasarelas de pago deben cumplir.

class ProcesadorPagoBase(ABC):
    @abstractmethod
    def procesar(self, pedido, datos_pago: dict) -> dict:
        """Método abstracto para procesar una transacción financiera."""
        pass

    @staticmethod
    def validar_monto(monto) -> bool:
        """
        Método Estático para función utilitaria que no depende de la instancia ni de la clase.
        """
        try:
            return Decimal(str(monto)) > Decimal('0.00')
        except (ValueError, TypeError):
            return False

# Cada pasarela hereda de ProcesadorPagoBase y sobreescribe el método procesar()

class ProcesadorYape(ProcesadorPagoBase):
    """Implementación concreta para pagos móviles con Yape (QR)"""

    def procesar(self, pedido, datos_pago: dict) -> dict:
        codigo = datos_pago.get('codigo_operacion') or 'YAP-ONLINE'
        return {
            'exito': True,
            'metodo': 'yape',
            'codigo_operacion': codigo,
            'mensaje': f'Pago vía Yape validado con código {codigo}'
        }


class ProcesadorPlin(ProcesadorPagoBase):
    """Implementación concreta para pagos móviles con Plin (QR)"""

    def procesar(self, pedido, datos_pago: dict) -> dict:
        codigo = datos_pago.get('codigo_operacion') or 'PLN-ONLINE'
        return {
            'exito': True,
            'metodo': 'plin',
            'codigo_operacion': codigo,
            'mensaje': f'Pago vía Plin validado con código {codigo}'
        }


class ProcesadorTarjeta(ProcesadorPagoBase):
    """Implementación concreta para tarjetas de Débito/Crédito Visa / Mastercard"""

    def procesar(self, pedido, datos_pago: dict) -> dict:
        codigo = datos_pago.get('codigo_operacion') or 'TC-ONLINE'
        return {
            'exito': True,
            'metodo': 'tarjeta',
            'codigo_operacion': codigo,
            'mensaje': f'Transacción con tarjeta aprobada exitosamente (Ref: {codigo})'
        }


class ProcesadorContraentrega(ProcesadorPagoBase):
    """Implementación concreta para pago contra entrega en efectivo"""

    def procesar(self, pedido, datos_pago: dict) -> dict:
        return {
            'exito': True,
            'metodo': 'contraentrega',
            'codigo_operacion': 'EFECTIVO-REPARTO',
            'mensaje': 'Pedido registrado para cobro contra entrega al momento del reparto'
        }


# Métodos de clase y función polimórfica que opera sobre la interfaz.

class FabricaPagos:
    """Fábrica de pasarelas de pago utilizando métodos de clase."""

    # Diccionario
    _PROCESADORES = {
        'yape': ProcesadorYape,
        'plin': ProcesadorPlin,
        'tarjeta': ProcesadorTarjeta,
        'contraentrega': ProcesadorContraentrega,
    }

    @classmethod
    def obtener_procesador(cls, metodo: str) -> ProcesadorPagoBase:
        """
        Método de Clase (@classmethod - Diapositiva 17):
        Recibe 'cls' como argumento y opera a nivel de clase.
        """
        clase_procesador = cls._PROCESADORES.get(metodo, ProcesadorYape)
        return clase_procesador()


def ejecutar_pago_polimorfico(procesador: ProcesadorPagoBase, pedido, datos_pago: dict) -> dict:
    """
    Función Polimórfica (Diapositiva 28):
    Acepta cualquier objeto que cumpla con la interfaz de ProcesadorPagoBase
    y ejecuta su método procesar() de manera transparente.
    """
    if not isinstance(procesador, ProcesadorPagoBase):
        raise TypeError("El procesador proporcionado debe ser una subclase de ProcesadorPagoBase.")
    return procesador.procesar(pedido, datos_pago)

# SERVICIO DE COMPROBANTES CON MÉTODO ESTÁTICO 

class ServicioComprobante:
    """Servicio utilitario para la gestión y numeración de comprobantes SUNAT."""

    @staticmethod
    def generar_numero_comprobante(tipo='boleta') -> str:
        # Método Estático Genera el correlativo oficial SUNAT (B001-XXXXXX o F001-XXXXXX).
        prefijo = 'B001' if tipo == 'boleta' else 'F001'
        ultimo = Comprobante.objects.filter(tipo=tipo).order_by('-id').first()
        if ultimo:
            correlativo = int(ultimo.serie_numero.split('-')[-1]) + 1
        else:
            correlativo = 1
        return f"{prefijo}-{correlativo:06d}"


# Mantener compatibilidad retrocompatible de función
def generar_numero_comprobante(tipo='boleta') -> str:
    return ServicioComprobante.generar_numero_comprobante(tipo=tipo)

