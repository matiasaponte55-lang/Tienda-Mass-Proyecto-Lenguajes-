# Vistas para autenticación, registro, perfil y panel de administración

from django.shortcuts import render, redirect
from django.contrib.auth import login, logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from apps.productos.models import Producto
from apps.ventas.models import Pedido
from apps.entregas.models import Entrega
from .forms import RegistroClienteForm


# Función para verificar si el usuario es administrador
def es_admin(user):
    return user.is_authenticated and (user.is_staff or getattr(user, 'rol', '') == 'admin')


# Función para verificar si el usuario es repartidor
def es_repartidor(user):
    return user.is_authenticated and getattr(user, 'rol', '') == 'repartidor' and not user.is_staff


# Función para verificar si el usuario es cliente
def es_cliente(user):
    return user.is_authenticated and getattr(user, 'rol', '') == 'cliente' and not user.is_staff


# Función para redirigir al usuario según su rol
def redirigir_por_rol(user):
    if es_admin(user):
        return redirect('usuarios:panel_admin')
    elif es_repartidor(user):
        return redirect('entregas:panel_repartidor')
    else:
        return redirect('productos:catalogo')


# Vista raíz del sitio: inicia obligatoriamente en Login si no está autenticado
def inicio_view(request):
    if request.user.is_authenticated:
        return redirigir_por_rol(request.user)
    return redirect('usuarios:login')


# Login unificado con redirección automática por rol
def login_view(request):
    if request.user.is_authenticated:
        return redirigir_por_rol(request.user)

    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f"¡Bienvenido, {user.first_name or user.username}!")
            return redirigir_por_rol(user)
        else:
            messages.error(request, "Usuario o contraseña incorrectos.")
    else:
        form = AuthenticationForm()

    return render(request, 'registration/login.html', {'form': form})


# Vista para el registro de clientes nuevos
def registro_view(request):
    if request.user.is_authenticated:
        return redirigir_por_rol(request.user)

    if request.method == 'POST':
        form = RegistroClienteForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, f"¡Bienvenido a Tiendas Mass, {user.first_name or user.username}!")
            return redirect('productos:catalogo')
    else:
        form = RegistroClienteForm()
    return render(request, 'usuarios/registro.html', {'form': form})


# Panel de Administración Central (Exclusivo para el rol Admin)
@login_required
def panel_admin_view(request):
    if not es_admin(request.user):
        messages.error(request, "Acceso exclusivo para administradores.")
        return redirigir_por_rol(request.user)

    # Métricas clave para la pantalla ejecutiva de administración
    total_productos = Producto.objects.count()
    productos_bajo_stock = Producto.objects.filter(activo=True, stock__lte=5).count()
    total_ventas = Pedido.objects.filter(estado__in=['pagado', 'en_camino', 'entregado']).count()
    entregas_pendientes = Entrega.objects.filter(estado__in=['preparando', 'en_camino']).count()

    context = {
        'total_productos': total_productos,
        'productos_bajo_stock': productos_bajo_stock,
        'total_ventas': total_ventas,
        'entregas_pendientes': entregas_pendientes,
    }
    return render(request, 'usuarios/panel_admin.html', context)


# Vista para ver y editar datos del perfil
@login_required
def perfil_view(request):
    user = request.user
    if request.method == 'POST':
        user.first_name = request.POST.get('first_name', '')
        user.last_name = request.POST.get('last_name', '')
        user.email = request.POST.get('email', '')
        user.telefono = request.POST.get('telefono', '')
        user.direccion = request.POST.get('direccion', '')
        user.save()
        messages.success(request, "Datos personales actualizados correctamente.")
        return redirect('usuarios:perfil')

    return render(request, 'usuarios/perfil.html', {'user': user})


# Vista para cerrar sesión
def logout_view(request):
    logout(request)
    messages.info(request, "Has cerrado sesión correctamente de Tiendas Mass.")
    return redirect('usuarios:login')
