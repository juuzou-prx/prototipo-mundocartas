from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Sum
from resultados.models import Resultado
from resultados.puntos import PUNTOS_POR_INSCRIPCION, inscripciones_validas


class Recompensa(models.Model):
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField(blank=True)
    costo_puntos = models.PositiveIntegerField(default=10, validators=[MinValueValidator(1)])
    activa = models.BooleanField(default=True)

    class Meta:
        ordering = ['costo_puntos', 'nombre']

    def __str__(self):
        return f'{self.nombre} ({self.costo_puntos} pts)'


class CanjeRecompensa(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='canjes')
    recompensa = models.ForeignKey(Recompensa, on_delete=models.PROTECT, related_name='canjes')
    puntos_gastados = models.PositiveIntegerField(default=0)
    fecha_canje = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-fecha_canje']

    def clean(self):
        if not self.usuario_id or not self.recompensa_id:
            return
        if not self.recompensa.activa:
            raise ValidationError('Esta recompensa no está disponible.')
        disponibles = resumen_puntos(self.usuario)['disponibles']
        if disponibles < 0:
            raise ValidationError('Tu saldo de puntos es negativo: no puedes canjear hasta que un administrador lo revise.')
        if disponibles < self.recompensa.costo_puntos:
            raise ValidationError('No tienes puntos suficientes para esta recompensa.')

    def save(self, *args, **kwargs):
        if not self.pk:
            # se guarda el costo del momento, por si el precio cambia despues
            self.puntos_gastados = self.recompensa.costo_puntos
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.usuario} canjeó {self.recompensa.nombre}'


def resumen_puntos(usuario):
    """Puntos canjeables del jugador: ganados - gastados.
    Los puntos ganados salen de las mismas inscripciones validas que usa el Ranking."""
    validas = inscripciones_validas().filter(usuario=usuario)
    ganados = validas.count() * PUNTOS_POR_INSCRIPCION
    ganados += Resultado.objects.filter(inscripcion__in=validas).aggregate(total=Sum('puntos'))['total'] or 0
    gastados = usuario.canjes.aggregate(total=Sum('puntos_gastados'))['total'] or 0
    return {'ganados': ganados, 'gastados': gastados, 'disponibles': ganados - gastados}