# Vistas del catálogo e inventario de productos

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import ProtectedError
from django.views.decorators.http import require_POST
from apps.usuarios.views import es_admin, es_cliente, redirigir_por_rol
from .models import Producto, Categoria
from .forms import ProductoForm


# Función para mostrar el catálogo solo a clientes autenticados
@login_required
def catalogo_view(request):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    categoria_id = request.GET.get('categoria')
    busqueda = request.GET.get('q')

    # Filtrar solo productos activos
    productos = Producto.objects.filter(activo=True)
    if categoria_id:
        productos = productos.filter(categoria_id=categoria_id)
    if busqueda:
        productos = productos.filter(nombre__icontains=busqueda)

    categorias = Categoria.objects.all()
    context = {
        'productos': productos,
        'categorias': categorias,
        'categoria_seleccionada': int(categoria_id) if categoria_id else None,
        'busqueda': busqueda,
    }
    return render(request, 'productos/catalogo.html', context)


# Función para ver el detalle de un producto solo para clientes autenticados
@login_required
def detalle_producto_view(request, pk):
    if not es_cliente(request.user):
        messages.error(request, "Acceso exclusivo para clientes.")
        return redirigir_por_rol(request.user)

    producto = get_object_or_404(Producto, pk=pk)
    return render(request, 'productos/detalle.html', {'producto': producto})


# Función para mostrar el inventario al administrador
@login_required
def inventario_view(request):
    if not es_admin(request.user):
        messages.error(request, "Acceso restringido a administradores.")
        return redirigir_por_rol(request.user)

    productos = list(Producto.objects.all().select_related('categoria'))

    # Programación funcional: cálculo de indicadores financieros y de stock
    valor_total_inventario = sum(p.precio * p.stock for p in productos)
    productos_bajo_stock = list(filter(lambda p: p.es_stock_bajo, productos))
    productos_por_vencer = list(filter(lambda p: p.estado_vencimiento in ['Vencido', 'Próximo a vencer'], productos))

    context = {
        'productos': productos,
        'total_productos': len(productos),
        'valor_inventario': valor_total_inventario,
        'conteo_stock_bajo': len(productos_bajo_stock),
        'conteo_por_vencer': len(productos_por_vencer),
    }
    return render(request, 'productos/inventario.html', context)


# Función para agregar un nuevo producto
@login_required
def crear_producto_view(request):
    if not es_admin(request.user):
        messages.error(request, "Acceso restringido.")
        return redirigir_por_rol(request.user)

    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Producto creado correctamente.")
            return redirect('productos:inventario')
    else:
        form = ProductoForm()
    return render(request, 'productos/form_producto.html', {'form': form, 'titulo': 'Nuevo Producto'})


# Función para editar un producto existente
@login_required
def editar_producto_view(request, pk):
    if not es_admin(request.user):
        messages.error(request, "Acceso restringido.")
        return redirigir_por_rol(request.user)

    producto = get_object_or_404(Producto, pk=pk)
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES, instance=producto)
        if form.is_valid():
            form.save()
            messages.success(request, "Producto actualizado con éxito.")
            return redirect('productos:inventario')
    else:
        form = ProductoForm(instance=producto)
    return render(request, 'productos/form_producto.html', {'form': form, 'titulo': 'Editar Producto', 'producto': producto})


# Función para alternar estado activo o inactivo de un producto
@login_required
def toggle_producto_view(request, pk):
    if not es_admin(request.user):
        messages.error(request, "Acceso restringido.")
        return redirigir_por_rol(request.user)
    producto = get_object_or_404(Producto, pk=pk)
    producto.activo = not producto.activo
    producto.save()
    messages.info(request, f"Estado del producto '{producto.nombre}' actualizado.")
    return redirect('productos:inventario')


# Función para eliminar un producto del inventario
@login_required
@require_POST
def eliminar_producto_view(request, pk):
    if not es_admin(request.user):
        messages.error(request, "Acceso restringido.")
        return redirigir_por_rol(request.user)

    producto = get_object_or_404(Producto, pk=pk)
    nombre = producto.nombre
    try:
        producto.delete()
        messages.success(request, f"Producto '{nombre}' eliminado correctamente del inventario.")
    except ProtectedError:
        messages.warning(
            request,
            f"No se puede eliminar '{nombre}' porque tiene pedidos registrados. "
            f"Puedes desactivarlo usando el botón de estado."
        )
    return redirect('productos:inventario')
