from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from apps.productos.models import Categoria, Producto
from apps.ventas.models import Pedido, DetallePedido

Usuario = get_user_model()


class EliminarProductoTests(TestCase):
    def setUp(self):
        self.admin_user = Usuario.objects.create_user(
            username='admin.prod',
            password='Password123!',
            rol='admin',
            is_staff=True
        )
        self.cliente = Usuario.objects.create_user(
            username='cliente.prod',
            password='Password123!',
            rol='cliente',
            dni='11223344'
        )
        self.categoria = Categoria.objects.create(nombre='Abarrotes')
        self.producto_libre = Producto.objects.create(
            nombre='Arroz Costeño 1kg',
            codigo='ARR-999',
            precio=Decimal('5.50'),
            stock=10,
            categoria=self.categoria
        )
        self.producto_con_pedido = Producto.objects.create(
            nombre='Aceite Primor 1L',
            codigo='ACE-999',
            precio=Decimal('12.50'),
            stock=10,
            categoria=self.categoria
        )
        pedido = Pedido.objects.create(
            cliente=self.cliente,
            numero_orden='ORD-TEST01',
            direccion_entrega='Av. Lima 100',
            telefono_contacto='987654321'
        )
        DetallePedido.objects.create(
            pedido=pedido,
            producto=self.producto_con_pedido,
            cantidad=1,
            precio_unitario=Decimal('12.50'),
            subtotal=Decimal('12.50')
        )

    def test_admin_puede_eliminar_producto_sin_pedidos(self):
        self.client.force_login(self.admin_user)
        r = self.client.post(reverse('productos:eliminar', args=[self.producto_libre.id]), follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Producto.objects.filter(id=self.producto_libre.id).exists())

    def test_admin_no_crashea_al_eliminar_producto_con_pedidos(self):
        self.client.force_login(self.admin_user)
        r = self.client.post(reverse('productos:eliminar', args=[self.producto_con_pedido.id]), follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertTrue(Producto.objects.filter(id=self.producto_con_pedido.id).exists())
        msgs = [str(m) for m in get_messages(r.wsgi_request)]
        self.assertTrue(any('pedidos registrados' in m for m in msgs))

    def test_cliente_no_puede_eliminar_producto(self):
        self.client.force_login(self.cliente)
        r = self.client.post(reverse('productos:eliminar', args=[self.producto_libre.id]))
        self.assertRedirects(r, reverse('productos:catalogo'))
        self.assertTrue(Producto.objects.filter(id=self.producto_libre.id).exists())
