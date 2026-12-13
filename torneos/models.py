from django.db import models
from datetime import datetime, timedelta
from django.utils import timezone

MINUTOS_ANTES_PARA_INICIAR = 30

class Juego(models.Model):
    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True)
    imagen = models.ImageField(upload_to='juegos/', blank=True, null=True)

    def __str__(self):
        return self.nombre

class Torneo(models.Model):
    ESTADOS = [
        ('programado', 'Programado'),
        ('en_progreso', 'En progreso'),
        ('finalizado', 'Finalizado'),
        ('cancelado', 'Cancelado'),
    ]

    nombre = models.CharField(max_length=150)
    juego = models.ForeignKey(Juego, on_delete=models.PROTECT, related_name='torneos')
    fecha = models.DateField()
    hora = models.TimeField()
    cupo_maximo = models.PositiveIntegerField()
    costo = models.PositiveIntegerField(default=0)
    reglas = models.TextField(blank=True)
    estado = models.CharField(max_length=20, choices=ESTADOS, default='programado')

    iniciado_el = models.DateTimeField(null=True, blank=True)
    finalizado_el = models.DateTimeField(null=True, blank=True)
    cancelado_el = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['fecha', 'hora']

    def __str__(self):
        return self.nombre
    
    def puede_iniciar(self):
        if self.estado != 'programado':
            return False
        hora_programada = datetime.combine(self.fecha, self.hora)
        desde = hora_programada - timedelta(minutes=MINUTOS_ANTES_PARA_INICIAR)
        return timezone.localtime().replace(tzinfo=None) >= desde
    
    def esta_abierto(self):
        return self.estado in ('programado', 'en_progreso')
    
    def tiene_pagos(self):
        return self.inscripciones.filter(pago__estado='pagado').exists()