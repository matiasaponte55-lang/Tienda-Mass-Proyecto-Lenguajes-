# Tienda Mass

Sistema web de ventas y control de pedidos desarrollado en **Python / Django** con **PostgreSQL**.

## Base de Datos

- **Motor:** PostgreSQL
- **Nombre de la BD:** `MassTienda`
- **Respaldo:** Disponible en la carpeta `backup_BD/` (`MassTienda_backup.sql` y `backup_MassTienda.json`)

## Ejecución

1. Instalar dependencias:
   ```bash
   pip install -r requirements.txt
   ```
2. Aplicar migraciones:
   ```bash
   python manage.py migrate
   ```
3. Iniciar el servidor:
   ```bash
   python manage.py runserver
   ```
4. Abrir en el navegador: `http://127.0.0.1:8000/`

## Roles del Sistema

- **Administrador (`admin`):** Gestión de productos, inventario, reportes de ventas y asignación de entregas.
  - Usuario de prueba: `admin` / Contraseña: `admin123`
- **Cliente (`cliente`):** Catálogo de productos, carrito de compras, checkout, pagos y seguimiento de pedidos (registro desde la web).
- **Repartidor (`repartidor`):** Panel de entregas asignadas y actualización de estado de envío.
