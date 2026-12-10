from django import forms
from .models import Juego, Torneo
from datetime import datetime
from django.utils import timezone


class JuegoForm(forms.ModelForm):
    class Meta:
        model = Juego
        fields = ['nombre', 'descripcion', 'imagen']

class TorneoForm(forms.ModelForm):
    class Meta:
        model = Torneo
        fields = ['nombre', 'juego', 'fecha', 'hora', 'cupo_maximo', 'costo', 'reglas']
        widgets = {
            'fecha': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'hora': forms.TimeInput(format='%H:%M', attrs={'type': 'time'}),
        }

    def clean(self):
        datos = super().clean()
        fecha = datos.get('fecha')
        hora = datos.get('hora')
        if fecha and hora and ({'fecha', 'hora'} & set(self.changed_data)):
            ahora = timezone.localtime().replace(tzinfo=None)
            if datetime.combine(fecha, hora) < ahora:
                self.add_error('fecha', 'La fecha y hora del torneo no pueden estar en el pasado.')
        return datos     