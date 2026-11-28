# Módulo de Ventas: Carrito de Compras único por cliente en Base de Datos

from decimal import Decimal
from apps.productos.models import Producto
from .models import ItemCarrito


class Carrito:
    # Atributo de clase constante
    TASA_IGV = Decimal('0.18')

    # Función para inicializar el carrito del cliente autenticado
    def __init__(self, request):
        self.request = request
        self.usuario = request.user if getattr(request, 'user', None) and request.user.is_authenticated else None
        self.__descuento = Decimal('0.00')

    # Función para obtener el descuento actual
    @property
    def descuento(self) -> Decimal:
        return self.__descuento

    # Función para validar y asignar el descuento
    @descuento.setter
    def descuento(self, porcentaje):
        porcentaje_dec = Decimal(str(porcentaje))
        if Decimal('0.00') <= porcentaje_dec <= Decimal('50.00'):
            self.__descuento = porcentaje_dec
        else:
            raise ValueError("El porcentaje de descuento debe encontrarse en el rango de 0% a 50%.")

    # Función para calcular el IGV de un subtotal
    @staticmethod
    def calcular_igv_estatico(subtotal: Decimal) -> Decimal:
        return round(Decimal(str(subtotal)) * Carrito.TASA_IGV, 2)

    # Función para obtener los ítems del carrito del cliente
    def _obtener_items_db(self):
        if not self.usuario:
            return ItemCarrito.objects.none()
        return ItemCarrito.objects.filter(cliente=self.usuario).select_related('producto').order_by('id')

    # Función para fusionar dos carritos
    def __add__(self, otro):
        if not isinstance(otro, Carrito):
            raise TypeError("La sobrecarga del operador '+' solo permite sumar objetos de tipo Carrito.")
        for item in otro:
            self.agregar(item['producto_id'], cantidad=item['cantidad'])
        return self

    # Función para recorrer los productos del carrito
    def __iter__(self):
        for item in self._obtener_items_db():
            subtotal = item.producto.precio * item.cantidad
            yield {
                'producto_id': item.producto.id,
                'nombre': item.producto.nombre,
                'precio': str(item.producto.precio),
                'cantidad': item.cantidad,
                'subtotal': subtotal,
            }

    # Función para contar el total de unidades en el carrito
    def __len__(self):
        return sum(item.cantidad for item in self._obtener_items_db())

    # Función para obtener la cantidad actual de un producto en el carrito
    def obtener_cantidad(self, producto_id) -> int:
        if not self.usuario:
            return 0
        item = ItemCarrito.objects.filter(cliente=self.usuario, producto_id=producto_id).first()
        return item.cantidad if item else 0

    # Función para agregar un producto al carrito validando stock
    def agregar(self, producto_id, cantidad=1):
        if not self.usuario:
            raise ValueError("Debes iniciar sesión para usar el carrito.")
        producto = Producto.objects.get(id=producto_id)
        item, creado = ItemCarrito.objects.get_or_create(
            cliente=self.usuario,
            producto=producto,
            defaults={'cantidad': 0}
        )
        nueva_cantidad = item.cantidad + cantidad
        if nueva_cantidad > producto.stock:
            if creado:
                item.delete()
            raise ValueError(
                f"No hay más stock disponible para {producto.nombre}. "
                f"Stock disponible: {producto.stock}."
            )
        item.cantidad = nueva_cantidad
        item.save(update_fields=['cantidad'])

    # Función para restar una unidad de un producto en el carrito
    def restar(self, producto_id):
        if not self.usuario:
            return
        item = ItemCarrito.objects.filter(cliente=self.usuario, producto_id=producto_id).first()
        if item:
            item.cantidad -= 1
            if item.cantidad <= 0:
                item.delete()
            else:
                item.save(update_fields=['cantidad'])

    # Función para eliminar un producto del carrito
    def eliminar(self, producto_id):
        if not self.usuario:
            return
        ItemCarrito.objects.filter(cliente=self.usuario, producto_id=producto_id).delete()

    # Función para vaciar el carrito del cliente
    def limpiar(self):
        if not self.usuario:
            return
        ItemCarrito.objects.filter(cliente=self.usuario).delete()

    # Función para calcular el subtotal del carrito
    def obtener_subtotal(self) -> Decimal:
        subtotal = sum((item.producto.precio * item.cantidad for item in self._obtener_items_db()), Decimal('0.00'))
        if self.__descuento > Decimal('0.00'):
            descuento_monto = subtotal * (self.__descuento / Decimal('100.00'))
            subtotal -= descuento_monto
        return round(subtotal, 2)

    # Función para calcular el IGV del carrito
    def obtener_igv(self) -> Decimal:
        return self.calcular_igv_estatico(self.obtener_subtotal())

    # Función para calcular el total final del carrito
    def obtener_total(self) -> Decimal:
        return self.obtener_subtotal() + self.obtener_igv()
