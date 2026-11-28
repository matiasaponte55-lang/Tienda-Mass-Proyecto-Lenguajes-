# Vistas de gestión logística, seguimiento y panel de repartidores

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from apps.ventas.models import Pedido
from apps.usuarios.models import Usuario
from apps.usuarios.views import es_admin, es_cliente, es_repartidor, redirigir_por_rol
from .models import Entrega


# Función para que el cliente o admin rastree el estado de un pedido
@login_required
def seguimiento_view(request, pedido_id):
    if es_admin(request.user):
        pedido = get_object_or_404(Pedido, id=pedido_id)
    elif es_cliente(request.user):
        pedido = get_object_or_404(Pedido, id=pedido_id, cliente=request.user)
    else:
        messages.error(request, "No tienes permiso para ver este seguimiento.")
        return redirigir_por_rol(request.user)

    entrega, _ = Entrega.objects.get_or_create(
        pedido=pedido,
        defaults={
            'zona': Entrega.detectar_zona_por_direccion(pedido.direccion_entrega),
            'estado': 'preparando',
        }
    )
    return render(request, 'entregas/seguimiento.html', {'pedido': pedido, 'entrega': entrega})


# Función para mostrar el panel de trabajo del repartidor
@login_required
def panel_repartidor_view(request):
    if not es_repartidor(request.user):
        messages.error(request, "Acceso restringido a repartidores autorizados.")
        return redirigir_por_rol(request.user)

    entregas = Entrega.objects.filter(repartidor=request.user).order_by('-fecha_asignacion')
    return render(request, 'entregas/panel_repartidor.html', {'entregas': entregas})


# Función para actualizar el estado de una entrega
@login_required
def actualizar_estado_view(request, entrega_id):
    if not (es_repartidor(request.user) or es_admin(request.user)):
        messages.error(request, "No tienes permiso para actualizar entregas.")
        return redirigir_por_rol(request.user)

    entrega = get_object_or_404(Entrega, id=entrega_id)
    if es_repartidor(request.user) and entrega.repartidor != request.user:
        messages.error(request, "Solo puedes actualizar tus entregas asignadas.")
        return redirect('entregas:panel_repartidor')
    
    if request.method == 'POST':
        nuevo_estado = request.POST.get('estado')
        if nuevo_estado in ['preparando', 'en_camino', 'entregado', 'fallido']:
            entrega.estado = nuevo_estado
            if nuevo_estado == 'entregado':
                entrega.fecha_entrega = timezone.now()
                entrega.pedido.estado = 'entregado'
            elif nuevo_estado == 'en_camino':
                entrega.fecha_entrega = None
                entrega.pedido.estado = 'en_camino'
            elif nuevo_estado == 'preparando':
                entrega.fecha_entrega = None
                entrega.pedido.estado = 'pagado'
            else:
                entrega.fecha_entrega = None
                entrega.pedido.estado = 'pagado'
            entrega.pedido.save(update_fields=['estado'])
            entrega.save()
            messages.success(request, f"Estado actualizado a: {entrega.get_estado_display()}")

    if es_repartidor(request.user):
        return redirect('entregas:panel_repartidor')
    return redirect('entregas:admin_entregas')


# Función para mostrar el panel de despacho al administrador
@login_required
def admin_entregas_view(request):
    if not es_admin(request.user):
        messages.error(request, "Acceso solo para administradores.")
        return redirigir_por_rol(request.user)

    # Asegurar que todo pedido pagado tenga su entrega en estado inicial
    for pedido_sin_entrega in Pedido.objects.filter(estado='pagado', entrega__isnull=True):
        Entrega.objects.create(
            pedido=pedido_sin_entrega,
            zona=Entrega.detectar_zona_por_direccion(pedido_sin_entrega.direccion_entrega),
            estado='preparando',
        )

    entregas = Entrega.objects.all().order_by('-fecha_asignacion')
    repartidores = Usuario.objects.filter(rol='repartidor', is_active=True)

    if request.method == 'POST':
        entrega_id = request.POST.get('entrega_id')
        repartidor_id = request.POST.get('repartidor_id')
        zona = request.POST.get('zona')

        entrega = get_object_or_404(Entrega, id=entrega_id)
        if repartidor_id:
            entrega.repartidor = get_object_or_404(Usuario, id=repartidor_id)
        if zona:
            entrega.zona = zona
        entrega.save()
        messages.success(request, f"Entrega #{entrega.pedido.numero_orden} reasignada.")
        return redirect('entregas:admin_entregas')

    context = {
        'entregas': entregas,
        'repartidores': repartidores,
    }
    return render(request, 'entregas/admin_entregas.html', context)
