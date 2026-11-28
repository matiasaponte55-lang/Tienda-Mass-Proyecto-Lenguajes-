from decimal import Decimal
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import TestCase
from django.urls import reverse

from apps.productos.models import Categoria, Producto
from apps.ventas.models import Pedido, ItemCarrito
from apps.entregas.models import Entrega

Usuario = get_user_model()


class StockControlAndAuthTests(TestCase):
    def setUp(self):
        self.cliente1 = Usuario.objects.create_user(
            username='juan.perez',
            password='Password123!',
            rol='cliente',
            dni='12345678',
            telefono='987654321',
            direccion='Av. Lima 123'
        )
        self.cliente2 = Usuario.objects.create_user(
            username='maria.lopez',
            password='Password123!',
            rol='cliente',
            dni='87654321',
            telefono='912345678',
            direccion='Av. Peru 456'
        )
        self.admin_user = Usuario.objects.create_user(
            username='admin.mass',
            password='Password123!',
            rol='admin',
            is_staff=True
        )
        self.repartidor_user = Usuario.objects.create_user(
            username='repartidor.mass',
            password='Password123!',
            rol='repartidor'
        )
        self.categoria = Categoria.objects.create(nombre='Bebidas y Gaseosas')
        self.producto = Producto.objects.create(
            nombre='Gaseosa Coca Cola 500ml',
            codigo='BEB-001',
            precio=Decimal('3.00'),
            stock=2,
            stock_minimo=5,
            categoria=self.categoria,
            activo=True
        )
        self.agotado = Producto.objects.create(
            nombre='Producto Agotado',
            codigo='BEB-002',
            precio=Decimal('5.00'),
            stock=0,
            stock_minimo=5,
            categoria=self.categoria,
            activo=True
        )

    def test_requiere_login_y_oculta_nav_en_login(self):
        rutas_protegidas = [
            reverse('productos:catalogo'),
            reverse('productos:detalle', args=[self.producto.id]),
            reverse('ventas:carrito'),
            reverse('ventas:agregar_carrito', args=[self.producto.id]),
            reverse('ventas:checkout'),
            reverse('usuarios:panel_admin'),
            reverse('entregas:panel_repartidor'),
        ]
        for ruta in rutas_protegidas:
            r = self.client.get(ruta)
            self.assertEqual(r.status_code, 302)
            self.assertIn('/usuarios/login/', r.url)

        r_login = self.client.get(reverse('usuarios:login'))
        self.assertEqual(r_login.status_code, 200)
        self.assertNotContains(r_login, '> Productos</a>')
        self.assertNotContains(r_login, 'Carrito')

    def test_bloqueo_estricto_por_roles(self):
        # Admin no puede entrar a vistas de cliente
        self.client.force_login(self.admin_user)
        r_admin_cat = self.client.get(reverse('productos:catalogo'))
        self.assertRedirects(r_admin_cat, reverse('usuarios:panel_admin'))
        r_admin_car = self.client.get(reverse('ventas:carrito'))
        self.assertRedirects(r_admin_car, reverse('usuarios:panel_admin'))

        # Repartidor no puede entrar a vistas de cliente ni admin
        self.client.force_login(self.repartidor_user)
        r_rep_cat = self.client.get(reverse('productos:catalogo'))
        self.assertRedirects(r_rep_cat, reverse('entregas:panel_repartidor'))
        r_rep_car = self.client.get(reverse('ventas:carrito'))
        self.assertRedirects(r_rep_car, reverse('entregas:panel_repartidor'))
        r_rep_adm = self.client.get(reverse('usuarios:panel_admin'))
        self.assertRedirects(r_rep_adm, reverse('entregas:panel_repartidor'))

        # Cliente no puede entrar a vistas de admin ni repartidor
        self.client.force_login(self.cliente1)
        r_cli_adm = self.client.get(reverse('usuarios:panel_admin'))
        self.assertRedirects(r_cli_adm, reverse('productos:catalogo'))
        r_cli_rep = self.client.get(reverse('entregas:panel_repartidor'))
        self.assertRedirects(r_cli_rep, reverse('productos:catalogo'))

    def test_carrito_unico_y_persistente_por_cliente(self):
        url_agregar = reverse('ventas:agregar_carrito', args=[self.producto.id])

        # Cliente 1 agrega 1 unidad y cierra sesión
        self.client.force_login(self.cliente1)
        self.client.get(url_agregar)
        self.assertEqual(ItemCarrito.objects.filter(cliente=self.cliente1).count(), 1)
        self.client.logout()

        # Cliente 2 inicia sesión y su carrito debe estar vacío
        self.client.force_login(self.cliente2)
        r_c2 = self.client.get(reverse('ventas:carrito'))
        self.assertContains(r_c2, 'Tu carrito está vacío')
        self.assertEqual(ItemCarrito.objects.filter(cliente=self.cliente2).count(), 0)
        self.client.logout()

        # Cliente 1 vuelve a iniciar sesión y mantiene su carrito
        self.client.force_login(self.cliente1)
        r_c1 = self.client.get(reverse('ventas:carrito'))
        self.assertContains(r_c1, self.producto.nombre)

    def test_agregar_carrito_respeta_stock_disponible(self):
        self.client.force_login(self.cliente1)
        url_agregar = reverse('ventas:agregar_carrito', args=[self.producto.id])

        r1 = self.client.get(url_agregar, follow=True)
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(ItemCarrito.objects.get(cliente=self.cliente1, producto=self.producto).cantidad, 1)

        r2 = self.client.get(url_agregar, follow=True)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(ItemCarrito.objects.get(cliente=self.cliente1, producto=self.producto).cantidad, 2)

        r3 = self.client.get(url_agregar, follow=True)
        self.assertEqual(r3.status_code, 200)
        self.assertEqual(ItemCarrito.objects.get(cliente=self.cliente1, producto=self.producto).cantidad, 2)
        msgs = [str(m) for m in get_messages(r3.wsgi_request)]
        self.assertTrue(any('No hay más stock disponible' in m for m in msgs))
        self.assertContains(r3, 'Stock disponible: 2')
        self.assertContains(r3, 'Stock máximo alcanzado')

    def test_agregar_producto_agotado_falla(self):
        self.client.force_login(self.cliente1)
        url_agregar = reverse('ventas:agregar_carrito', args=[self.agotado.id])
        r = self.client.get(url_agregar, follow=True)
        self.assertEqual(r.status_code, 200)
        self.assertFalse(ItemCarrito.objects.filter(cliente=self.cliente1, producto=self.agotado).exists())
        msgs = [str(m) for m in get_messages(r.wsgi_request)]
        self.assertTrue(any('agotado' in m for m in msgs))

    def test_checkout_y_pago_validan_y_descuentan_stock(self):
        self.client.force_login(self.cliente1)
        url_agregar = reverse('ventas:agregar_carrito', args=[self.producto.id])
        self.client.get(url_agregar)
        self.client.get(url_agregar)

        self.producto.stock = 1
        self.producto.save()
        r_fail = self.client.post(reverse('ventas:checkout'), {
            'direccion': 'Av. Lima 123',
            'telefono': '987654321',
        }, follow=True)
        self.assertEqual(Pedido.objects.count(), 0)
        msgs = [str(m) for m in get_messages(r_fail.wsgi_request)]
        self.assertTrue(any('Stock insuficiente' in m for m in msgs))

        self.producto.stock = 2
        self.producto.save()
        self.client.post(reverse('ventas:checkout'), {
            'direccion': 'Av. Lima 123',
            'telefono': '987654321',
        })
        self.assertEqual(Pedido.objects.count(), 1)
        pedido = Pedido.objects.first()

        r_pago = self.client.post(reverse('pagos:procesar', args=[pedido.id]), {
            'metodo': 'yape',
            'tipo_comprobante': 'boleta',
        }, follow=True)
        self.assertEqual(r_pago.status_code, 200)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 0)
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, 'pagado')

    def test_footer_eliminado_de_base(self):
        r = self.client.get(reverse('usuarios:login'))
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, 'Proyecto Final UTP')
        self.assertNotContains(r, 'Desarrollado en Django & PostgreSQL')

    def test_entrega_en_preparacion_y_cambio_estado_repartidor(self):
        # Cliente compra con dirección en Miraflores (Lima Sur)
        self.client.force_login(self.cliente1)
        self.client.get(reverse('ventas:agregar_carrito', args=[self.producto.id]))
        self.client.post(reverse('ventas:checkout'), {
            'direccion': 'Av. Larco 450, Miraflores',
            'telefono': '987654321',
        })
        pedido = Pedido.objects.first()
        self.client.post(reverse('pagos:procesar', args=[pedido.id]), {
            'metodo': 'yape',
            'tipo_comprobante': 'boleta',
        })

        entrega = Entrega.objects.get(pedido=pedido)
        self.assertEqual(entrega.estado, 'preparando')
        self.assertEqual(entrega.zona, 'lima_sur')
        self.client.logout()

        # Admin asigna repartidor
        self.client.force_login(self.admin_user)
        self.client.post(reverse('entregas:admin_entregas'), {
            'entrega_id': entrega.id,
            'repartidor_id': self.repartidor_user.id,
            'zona': 'lima_sur',
        })
        self.client.logout()

        # Repartidor ve la entrega en 'En Preparación' y la actualiza a 'En Camino'
        self.client.force_login(self.repartidor_user)
        r_panel = self.client.get(reverse('entregas:panel_repartidor'))
        self.assertContains(r_panel, pedido.numero_orden)
        self.assertContains(r_panel, 'En Preparación')

        self.client.post(reverse('entregas:actualizar_estado', args=[entrega.id]), {
            'estado': 'en_camino',
        })
        entrega.refresh_from_db()
        pedido.refresh_from_db()
        self.assertEqual(entrega.estado, 'en_camino')
        self.assertEqual(pedido.estado, 'en_camino')

    def test_checkout_valida_telefono_y_direccion_sin_error_bd(self):
        self.client.force_login(self.cliente1)
        self.client.get(reverse('ventas:agregar_carrito', args=[self.producto.id]))

        # Teléfono con más de 9 dígitos no debe crashear ni crear pedido
        r_largo = self.client.post(reverse('ventas:checkout'), {
            'direccion': 'Av. Larco 450, Miraflores',
            'telefono': '987654321012',
        })
        self.assertEqual(r_largo.status_code, 200)
        self.assertEqual(Pedido.objects.count(), 0)
        msgs = [str(m) for m in get_messages(r_largo.wsgi_request)]
        self.assertTrue(any('teléfono no es correcto' in m for m in msgs))

        # Teléfono con letras o menos de 9 dígitos tampoco debe crear pedido
        r_corto = self.client.post(reverse('ventas:checkout'), {
            'direccion': 'Av. Larco 450, Miraflores',
            'telefono': '98765',
        })
        self.assertEqual(r_corto.status_code, 200)
        self.assertEqual(Pedido.objects.count(), 0)

        # Dirección vacía tampoco debe crear pedido
        r_dir = self.client.post(reverse('ventas:checkout'), {
            'direccion': '   ',
            'telefono': '987654321',
        })
        self.assertEqual(r_dir.status_code, 200)
        self.assertEqual(Pedido.objects.count(), 0)

    def test_pago_valida_documento_segun_comprobante(self):
        self.client.force_login(self.cliente1)
        self.client.get(reverse('ventas:agregar_carrito', args=[self.producto.id]))
        self.client.post(reverse('ventas:checkout'), {
            'direccion': 'Av. Larco 450, Miraflores',
            'telefono': '987654321',
        })
        pedido = Pedido.objects.first()

        # Factura con DNI (8 dígitos) en lugar de RUC (11 dígitos) debe rechazarse
        r_fail = self.client.post(reverse('pagos:procesar', args=[pedido.id]), {
            'metodo': 'yape',
            'tipo_comprobante': 'factura',
            'documento_cliente': '12345678',
        })
        self.assertEqual(r_fail.status_code, 200)
        pedido.refresh_from_db()
        self.assertEqual(pedido.estado, 'pendiente')
        msgs = [str(m) for m in get_messages(r_fail.wsgi_request)]
        self.assertTrue(any('RUC de 11 dígitos' in m for m in msgs))
