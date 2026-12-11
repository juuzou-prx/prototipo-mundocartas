from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Count, Sum
from django.db.models.signals import post_delete, post_save
from inscripciones.models import Asistencia, Inscripcion, Pago
from torneos.models import Juego, Torneo
from .puntos import inscripciones_validas, puntos_de_posicion


class Resultado(models.Model):
    inscripcion = models.OneToOneField(Inscripcion, on_delete=models.CASCADE, related_name='resultado')
    posicion = models.PositiveIntegerField()
    puntos = models.PositiveIntegerField(default=0, editable=False)  # se calcula solo desde la posicion

    class Meta:
        ordering = ['posicion']

    def clean(self):
        if not self.inscripcion_id:
            return
        # solo suman quienes cumplen todas las reglas de puntos (ver puntos.py)
        if not inscripciones_validas().filter(pk=self.inscripcion_id).exists():
            raise ValidationError(
                'Solo se puede registrar resultado a jugadores con inscripción activa, asistencia '
                'registrada y pago al día (o torneo gratuito), en torneos no cancelados.')
        # no repetir posicion dentro del mismo torneo (HU21)
        repetida = Resultado.objects.filter(
            inscripcion__torneo=self.inscripcion.torneo, posicion=self.posicion
        ).exclude(pk=self.pk)
        if repetida.exists():
            raise ValidationError('Ya existe otro jugador con esa posición en este torneo.')

    def save(self, *args, **kwargs):
        # los puntos salen siempre de la posicion: nadie los escribe a mano
        self.puntos = puntos_de_posicion(self.posicion)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.inscripcion} - puesto {self.posicion}'


class Ranking(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='rankings')
    juego = models.ForeignKey(Juego, on_delete=models.CASCADE, related_name='rankings')
    puntos_acumulados = models.PositiveIntegerField(default=0)
    torneos_jugados = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['juego__nombre', '-puntos_acumulados', 'usuario__username']
        unique_together = ['usuario', 'juego']

    @classmethod
    def recalcular(cls):
        """Suma los puntos de los resultados por jugador y por juego (HU23)."""
        totales = (Resultado.objects.filter(inscripcion__in=inscripciones_validas())
                   .order_by()
                   .values('inscripcion__usuario', 'inscripcion__torneo__juego')
                   .annotate(puntos=Sum('puntos'), torneos=Count('id')))
        with transaction.atomic():
            # el ranking se puede reconstruir siempre desde los resultados
            cls.objects.all().delete()
            cls.objects.bulk_create([
                cls(usuario_id=t['inscripcion__usuario'],
                    juego_id=t['inscripcion__torneo__juego'],
                    puntos_acumulados=t['puntos'],
                    torneos_jugados=t['torneos'])
                for t in totales
            ])

    def __str__(self):
        return f'{self.usuario} - {self.juego} - {self.puntos_acumulados} pts'


# El ranking se recalcula solo cuando cambia cualquier dato que afecta los puntos:
# el resultado, la inscripcion, el pago, la asistencia o el torneo.
def actualizar_ranking(sender, **kwargs):
    Ranking.recalcular()


for _modelo in (Resultado, Inscripcion, Pago, Asistencia, Torneo):
    post_save.connect(actualizar_ranking, sender=_modelo)
    post_delete.connect(actualizar_ranking, sender=_modelo)