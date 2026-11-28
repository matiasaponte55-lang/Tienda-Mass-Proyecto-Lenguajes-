# Vistas del proceso de compra, carrito, checkout e historial

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum, Count
import uuid
from apps.usuarios.models import Usuario
from apps.usuarios.views import es_admin, es_cliente, redirigir_por_rol
from .carrito import Carrito
from .models import Pedido, DetallePedido
from apps.productos.models import Producto


# Función para visualizar el carrito del cliente autenticado
@login_required
def ver_carrito_view(request):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    carrito = Carrito(request)
    items_raw = list(carrito)
    producto_ids = [item['producto_id'] for item in items_raw]
    productos_map = Producto.objects.in_bulk(producto_ids)

    items_carrito = []
    for item in items_raw:
        producto = productos_map.get(item['producto_id'])
        stock_disp = producto.stock if (producto and producto.activo) else 0
        item['stock_disponible'] = stock_disp
        if item['cantidad'] > stock_disp:
            messages.warning(
                request,
                f"La cantidad de {item['nombre']} en tu carrito ({item['cantidad']}) "
                f"supera el stock disponible ({stock_disp})."
            )
        items_carrito.append(item)

    context = {
        'carrito': carrito,
        'items_carrito': items_carrito,
        'subtotal': carrito.obtener_subtotal(),
        'igv': carrito.obtener_igv(),
        'total': carrito.obtener_total(),
    }
    return render(request, 'ventas/carrito.html', context)


# Función para agregar un producto al carrito del cliente
@login_required
def agregar_carrito_view(request, producto_id):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    carrito = Carrito(request)
    producto = get_object_or_404(Producto, id=producto_id)
    if not producto.activo or producto.stock <= 0:
        messages.error(request, f"Lo sentimos, {producto.nombre} está agotado.")
        return redirect('productos:catalogo')

    cantidad_actual = carrito.obtener_cantidad(producto.id)
    if cantidad_actual >= producto.stock:
        messages.error(
            request,
            f"No hay más stock disponible para {producto.nombre}. "
            f"Stock disponible: {producto.stock} unidad(es)."
        )
        return redirect('ventas:carrito')

    try:
        carrito.agregar(producto_id=producto.id)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('ventas:carrito')

    messages.success(request, f"{producto.nombre} agregado al carrito.")
    return redirect('ventas:carrito')


# Función para restar una unidad del carrito
@login_required
def restar_carrito_view(request, producto_id):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    carrito = Carrito(request)
    carrito.restar(producto_id=producto_id)
    return redirect('ventas:carrito')


# Función para eliminar un producto del carrito
@login_required
def eliminar_carrito_view(request, producto_id):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    carrito = Carrito(request)
    carrito.eliminar(producto_id=producto_id)
    messages.warning(request, "Producto retirado del carrito.")
    return redirect('ventas:carrito')


# Función para confirmar el pedido en checkout
@login_required
def checkout_view(request):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)
    carrito = Carrito(request)
    if len(carrito) == 0:
        messages.error(request, "Tu carrito está vacío.")
        return redirect('productos:catalogo')

    items_raw = list(carrito)
    producto_ids = [item['producto_id'] for item in items_raw]
    productos_map = Producto.objects.in_bulk(producto_ids)

    for item in items_raw:
        producto = productos_map.get(item['producto_id'])
        if not producto or not producto.activo or producto.stock < item['cantidad']:
            stock_disp = producto.stock if (producto and producto.activo) else 0
            messages.error(
                request,
                f"Stock insuficiente para {item['nombre']}. "
                f"Disponible: {stock_disp} unidad(es)."
            )
            return redirect('ventas:carrito')

    direccion_val = getattr(request.user, 'direccion', '') or ''
    telefono_val = getattr(request.user, 'telefono', '') or ''

    if request.method == 'POST':
        direccion = (request.POST.get('direccion') or '').strip()
        telefono = (request.POST.get('telefono') or '').strip()
        direccion_val = direccion
        telefono_val = telefono

        errores = False
        if not direccion or len(direccion) < 5:
            messages.error(request, "La dirección de entrega debe tener al menos 5 caracteres.")
            errores = True
        elif len(direccion) > 255:
            messages.error(request, "La dirección de entrega no puede superar los 255 caracteres.")
            errores = True

        if not Usuario.validar_telefono_peruano(telefono):
            messages.error(request, "El número de teléfono no es correcto. Debe contener exactamente 9 dígitos numéricos.")
            errores = True

        if errores:
            return render(request, 'ventas/checkout.html', {
                'carrito': carrito,
                'subtotal': carrito.obtener_subtotal(),
                'igv': carrito.obtener_igv(),
                'total': carrito.obtener_total(),
                'direccion_val': direccion_val,
                'telefono_val': telefono_val,
            })

        with transaction.atomic():
            productos_bloqueados = {}
            for item in items_raw:
                producto = Producto.objects.select_for_update().get(id=item['producto_id'])
                if not producto.activo or producto.stock < item['cantidad']:
                    messages.error(
                        request,
                        f"Stock insuficiente para {producto.nombre}. "
                        f"Disponible: {producto.stock} unidad(es)."
                    )
                    return redirect('ventas:carrito')
                productos_bloqueados[item['producto_id']] = producto

            # Generación de número de orden único mediante método de clase (Diapositiva 17)
            numero_orden = Pedido.generar_codigo_orden()

            pedido = Pedido.objects.create(
                cliente=request.user,
                numero_orden=numero_orden,
                subtotal=carrito.obtener_subtotal(),
                igv=carrito.obtener_igv(),
                total=carrito.obtener_total(),
                direccion_entrega=direccion,
                telefono_contacto=telefono,
            )

            for item in items_raw:
                DetallePedido.objects.create(
                    pedido=pedido,
                    producto=productos_bloqueados[item['producto_id']],
                    cantidad=item['cantidad'],
                    precio_unitario=item['precio'],
                    subtotal=item['subtotal']
                )

        carrito.limpiar()
        messages.success(request, f"¡Pedido #{pedido.numero_orden} registrado con éxito!")
        return redirect('pagos:procesar', pedido_id=pedido.id)

    return render(request, 'ventas/checkout.html', {
        'carrito': carrito,
        'subtotal': carrito.obtener_subtotal(),
        'igv': carrito.obtener_igv(),
        'total': carrito.obtener_total(),
        'direccion_val': direccion_val,
        'telefono_val': telefono_val,
    })


# Función para que el cliente consulte su historial de compras
@login_required
def mis_pedidos_view(request):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    pedidos = Pedido.objects.filter(cliente=request.user).order_by('-fecha')
    return render(request, 'ventas/mis_pedidos.html', {'pedidos': pedidos})


# Función para consultar el detalle de un pedido específico
@login_required
def detalle_pedido_view(request, pedido_id):
    if es_admin(request.user):
        pedido = get_object_or_404(Pedido, id=pedido_id)
    elif es_cliente(request.user):
        pedido = get_object_or_404(Pedido, id=pedido_id, cliente=request.user)
    else:
        messages.error(request, "No tienes permiso para ver este pedido.")
        return redirigir_por_rol(request.user)
    return render(request, 'ventas/detalle_pedido.html', {'pedido': pedido})


# Función para mostrar reportes de ventas al administrador
@login_required
def reportes_ventas_view(request):
    if not es_admin(request.user):
        messages.error(request, "Acceso solo para administradores.")
        return redirigir_por_rol(request.user)

    pedidos_pagados = Pedido.objects.filter(estado__in=['pagado', 'en_camino', 'entregado'])
    
    # Programación funcional: Agregaciones de ingresos y totales
    total_ingresos = pedidos_pagados.aggregate(Sum('total'))['total__sum'] or 0
    total_pedidos = pedidos_pagados.count()

    # Productos más vendidos
    top_productos = (
        DetallePedido.objects.filter(pedido__in=pedidos_pagados)
        .values('producto__nombre')
        .annotate(total_vendidos=Sum('cantidad'), total_recaudado=Sum('subtotal'))
        .order_by('-total_vendidos')[:5]
    )

    ultimos_pedidos = Pedido.objects.all().order_by('-fecha')[:10]

    context = {
        'total_ingresos': total_ingresos,
        'total_pedidos': total_pedidos,
        'top_productos': top_productos,
        'ultimos_pedidos': ultimos_pedidos,
    }
    return render(request, 'ventas/reportes.html', context)
