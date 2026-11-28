# Vistas para pasarela de pagos y comprobantes electrónicos

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from apps.productos.models import Producto
from apps.usuarios.views import es_cliente, redirigir_por_rol
from apps.ventas.models import Pedido
from apps.entregas.models import Entrega
from .models import Pago, Comprobante
from .services import FabricaPagos, ejecutar_pago_polimorfico, ServicioComprobante


# Función para seleccionar método de pago y procesar la compra del cliente
@login_required
def procesar_pago_view(request, pedido_id):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    pedido = get_object_or_404(Pedido, id=pedido_id, cliente=request.user)

    if pedido.estado == 'pagado' and hasattr(pedido, 'comprobante'):
        return redirect('pagos:ver_comprobante', comprobante_id=pedido.comprobante.id)

    if request.method == 'POST':
        metodo = request.POST.get('metodo', 'yape')
        codigo_op = (request.POST.get('codigo_operacion') or '').strip()
        tipo_comprobante = request.POST.get('tipo_comprobante', 'boleta')
        doc_cliente = (request.POST.get('documento_cliente') or getattr(request.user, 'dni', '') or '').strip()

        errores_pago = False
        if tipo_comprobante not in ('boleta', 'factura'):
            messages.error(request, "Tipo de comprobante no válido.")
            errores_pago = True
        elif tipo_comprobante == 'boleta' and (not doc_cliente.isdigit() or len(doc_cliente) != 8):
            messages.error(request, "El número de documento no es correcto. Para Boleta debe ingresar un DNI de 8 dígitos numéricos.")
            errores_pago = True
        elif tipo_comprobante == 'factura' and (not doc_cliente.isdigit() or len(doc_cliente) != 11):
            messages.error(request, "El número de documento no es correcto. Para Factura debe ingresar un RUC de 11 dígitos numéricos.")
            errores_pago = True

        if len(codigo_op) > 50:
            messages.error(request, "El código de operación no puede superar los 50 caracteres.")
            errores_pago = True

        if errores_pago:
            return render(request, 'pagos/procesar.html', {
                'pedido': pedido,
                'doc_cliente_val': doc_cliente,
                'tipo_comprobante_val': tipo_comprobante,
                'metodo_val': metodo,
                'codigo_op_val': codigo_op,
            })

        with transaction.atomic():
            pedido = get_object_or_404(
                Pedido.objects.select_for_update(),
                id=pedido_id,
                cliente=request.user
            )
            if pedido.estado == 'pagado' and hasattr(pedido, 'comprobante'):
                return redirect('pagos:ver_comprobante', comprobante_id=pedido.comprobante.id)

            detalles = list(pedido.detalles.select_related('producto'))
            productos_bloqueados = {}
            for detalle in detalles:
                producto = Producto.objects.select_for_update().get(id=detalle.producto_id)
                if not producto.activo or producto.stock < detalle.cantidad:
                    messages.error(
                        request,
                        f"Stock insuficiente para {producto.nombre}. "
                        f"Disponible: {producto.stock}, solicitado: {detalle.cantidad}."
                    )
                    return redirect('ventas:detalle_pedido', pedido_id=pedido.id)
                productos_bloqueados[detalle.producto_id] = producto

            # Obtener la instancia concreta del procesador mediante el método de clase
            procesador = FabricaPagos.obtener_procesador(metodo)
            # Ejecutar el pago de forma polimórfica a través de la interfaz común
            resultado_pago = ejecutar_pago_polimorfico(procesador, pedido, {'codigo_operacion': codigo_op})

            # Registrar el pago
            pago, _ = Pago.objects.get_or_create(
                pedido=pedido,
                defaults={
                    'metodo': resultado_pago['metodo'],
                    'monto': pedido.total,
                    'codigo_operacion': resultado_pago['codigo_operacion'],
                    'estado': 'aprobado'
                }
            )

            # Generar comprobante electrónico con correlativo SUNAT (Método estático)
            serie = ServicioComprobante.generar_numero_comprobante(tipo=tipo_comprobante)
            comprobante, _ = Comprobante.objects.get_or_create(
                pedido=pedido,
                defaults={
                    'tipo': tipo_comprobante,
                    'serie_numero': serie,
                    'documento_cliente': doc_cliente,
                    'nombre_cliente': request.user.get_full_name() or request.user.username,
                    'subtotal': pedido.subtotal,
                    'igv': pedido.igv,
                    'total': pedido.total,
                }
            )

            # Actualizar estado del pedido a 'pagado'
            pedido.estado = 'pagado'
            pedido.save()

            # Crear entrega inicial en estado 'En Preparación' con zona detectada
            Entrega.objects.get_or_create(
                pedido=pedido,
                defaults={
                    'zona': Entrega.detectar_zona_por_direccion(pedido.direccion_entrega),
                    'estado': 'preparando',
                }
            )

            # Descontar stock de los productos vendidos
            for detalle in detalles:
                producto = productos_bloqueados[detalle.producto_id]
                producto.stock -= detalle.cantidad
                producto.save(update_fields=['stock'])

        messages.success(request, f"¡Pago confirmado! Comprobante emitido: {comprobante.serie_numero}")
        return redirect('pagos:ver_comprobante', comprobante_id=comprobante.id)

    return render(request, 'pagos/procesar.html', {'pedido': pedido})


# Función para visualizar la Boleta o Factura electrónica del cliente
@login_required
def ver_comprobante_view(request, comprobante_id):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    comprobante = get_object_or_404(Comprobante, id=comprobante_id, pedido__cliente=request.user)
    return render(request, 'pagos/comprobante.html', {'comprobante': comprobante, 'pedido': comprobante.pedido})
