# Módulo: Autenticación y Usuarios con roles

from django.db import models
from django.contrib.auth.models import AbstractUser


# Modelo personalizado de usuario para manejar roles y datos peruanos
class Usuario(AbstractUser):
    ROLES = (
        ('cliente', 'Cliente'),
        ('admin', 'Administrador'),
        ('repartidor', 'Repartidor'),
    )

    rol = models.CharField(max_length=20, choices=ROLES, default='cliente')
    dni = models.CharField(max_length=8, unique=True, null=True, blank=True)
    telefono = models.CharField(max_length=15, blank=True)
    direccion = models.CharField(max_length=255, blank=True)

    class Meta:
        verbose_name = 'Usuario'
        verbose_name_plural = 'Usuarios'

    def __str__(self):
        return f"{self.username} ({self.get_rol_display()})"

    def es_administrador(self):
        return self.rol == 'admin' or self.is_superuser

    def es_repartidor(self):
        return self.rol == 'repartidor'

    # Metodo estatico, validar corretamente el DNI
    @staticmethod
    def validar_dni_peruano(dni: str) -> bool:
        #Valida que el DNI peruano tenga exactamente 8 dígitos numéricos.
        
        return bool(dni and len(str(dni).strip()) == 8 and str(dni).strip().isdigit())

    @staticmethod
    def validar_telefono_peruano(telefono: str) -> bool:
        #Valida formato de número celular peruano (9 dígitos numéricos).
        
        cadena = str(telefono).strip()
        return bool(cadena and len(cadena) == 9 and cadena.isdigit())
