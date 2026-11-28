# Procesador de contexto para mostrar el conteo del carrito solo a clientes

from apps.usuarios.views import es_cliente
from .carrito import Carrito


# Función para devolver la cantidad de productos en el carrito del cliente
def carrito_contador(request):
    try:
        if es_cliente(request.user):
            carrito = Carrito(request)
            return {'carrito_items_count': len(carrito)}
        return {'carrito_items_count': 0}
    except Exception:
        return {'carrito_items_count': 0}
