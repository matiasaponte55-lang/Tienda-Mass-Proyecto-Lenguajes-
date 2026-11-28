# Módulo: Logística, Despacho y Asignación de Repartidores

from django.db import models
from django.conf import settings
from apps.ventas.models import Pedido


# Modelo para la gestión y seguimiento logístico de entregas en Lima
class Entrega(models.Model):
    ZONAS_LIMA = (
        ('lima_centro', 'Lima Centro (Cercado, Breña, La Victoria)'),
        ('lima_norte', 'Lima Norte (Los Olivos, SMP, Comas)'),
        ('lima_sur', 'Lima Sur (Miraflores, Surco, Chorrillos)'),
        ('lima_este', 'Lima Este (SJL, Ate, Santa Anita)'),
    )

    ESTADOS_ENTREGA = (
        ('preparando', 'En Preparación'),
        ('en_camino', 'En Camino al Domicilio'),
        ('entregado', 'Entregado con Éxito'),
        ('fallido', 'Intento Fallido'),
    )

    pedido = models.OneToOneField(Pedido, on_delete=models.CASCADE, related_name='entrega')
    repartidor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='entregas_asignadas'
    )
    zona = models.CharField(max_length=50, choices=ZONAS_LIMA, default='lima_centro')
    estado = models.CharField(max_length=20, choices=ESTADOS_ENTREGA, default='preparando')
    fecha_asignacion = models.DateTimeField(auto_now_add=True)
    fecha_entrega = models.DateTimeField(null=True, blank=True)
    observaciones = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Entrega'
        verbose_name_plural = 'Entregas y Envíos'

    def __str__(self):
        return f"Entrega Pedido #{self.pedido.numero_orden} - {self.get_estado_display()}"

    # Función para detectar la zona de Lima según la dirección de entrega
    @staticmethod
    def detectar_zona_por_direccion(direccion: str) -> str:
        texto = (direccion or '').lower()
        if any(d in texto for d in ['miraflores', 'surco', 'chorrillos', 'barranco', 'san borja', 'san isidro', 'surquillo', 'villa el salvador', 'villa maria', 'lurin']):
            return 'lima_sur'
        if any(d in texto for d in ['los olivos', 'smp', 'san martin', 'comas', 'independencia', 'puente piedra', 'carabayllo']):
            return 'lima_norte'
        if any(d in texto for d in ['sjl', 'san juan de lurigancho', 'ate', 'santa anita', 'la molina', 'el agustino', 'chaclacayo']):
            return 'lima_este'
        return 'lima_centro'

    # Metodos
    @staticmethod
    def estimar_tiempo_entrega(zona: str) -> str:
        #Retorna el tiempo estimado.
        tiempos = {
            'lima_centro': '30 a 45 minutos',
            'lima_sur': '45 a 60 minutos',
            'lima_norte': '60 a 90 minutos',
            'lima_este': '60 a 90 minutos',
        }
        return tiempos.get(zona, '45 a 60 minutos')
    #Inicia la ruta 
    def iniciar_ruta(self):
        self.estado = 'en_camino'
        self.save(update_fields=['estado'])
        self.pedido.actualizar_estado('en_camino')
    #Completa la entreda
    def completar_entrega(self, nota=''):
        from django.utils import timezone
        self.estado = 'entregado'
        self.fecha_entrega = timezone.now()
        if nota:
            self.observaciones = f"{self.observaciones}\n{nota}".strip()
        self.save(update_fields=['estado', 'fecha_entrega', 'observaciones'])
        self.pedido.actualizar_estado('entregado')
