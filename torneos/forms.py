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
            'nombre': forms.TextInput(attrs={'maxlength': 50}),
            'fecha': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'hora': forms.TimeInput(format='%H:%M', attrs={'type': 'time'}),
            'cupo_maximo': forms.NumberInput(attrs={'min': 4, 'max': 40}),
            'costo': forms.NumberInput(attrs={'min': 0, 'max': 100000}),
            'reglas': forms.Textarea(attrs={'rows': 4, 'maxlength': 600}),
        }

    def fecha_es_pasada(self, fecha, hora):
        ahora = timezone.localtime().replace(tzinfo=None)
        return datetime.combine(fecha, hora) < ahora

    def inscritos_activos(self):
        if self.instance.pk:
            return self.instance.inscripciones.filter(estado='activa').count()
        return 0

    def clean(self):
        datos = super().clean()
        fecha = datos.get('fecha')
        hora = datos.get('hora')
        cupo = datos.get('cupo_maximo')

        cambio_fecha_u_hora = 'fecha' in self.changed_data or 'hora' in self.changed_data
        if fecha and hora and cambio_fecha_u_hora and self.fecha_es_pasada(fecha, hora):
            self.add_error('fecha', 'La fecha y hora del torneo no pueden estar en el pasado.')

        inscritos = self.inscritos_activos()
        if cupo is not None and cupo < inscritos:
            self.add_error('cupo_maximo', f'No puedes dejar el cupo en {cupo}: ya hay {inscritos} inscritos.')
        return datos

    def clean_nombre(self):
        nombre = self.cleaned_data['nombre'].strip()
        if len(nombre) > 50:
            raise forms.ValidationError('El nombre del torneo no puede superar los 50 caracteres.')
        return nombre

    def clean_costo(self):
        costo = self.cleaned_data['costo']
        if costo is not None and (costo < 0 or costo > 100000):
            raise forms.ValidationError('El costo debe estar entre $0 (gratis) y $100.000.')
        return costo

    def clean_reglas(self):
        reglas = self.cleaned_data.get('reglas', '')
        if len(reglas) > 600:
            raise forms.ValidationError('Las reglas no pueden superar los 600 caracteres.')
        return reglas

    def clean_cupo_maximo(self):
        cupo = self.cleaned_data['cupo_maximo']
        if cupo is not None and (cupo < 4 or cupo > 40):
            raise forms.ValidationError('El cupo debe estar entre 4 y 40 jugadores.')
        return cupo

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk and self.instance.tiene_pagos():
            self.fields['costo'].disabled = True
            self.fields['costo'].help_text = 'No se puede cambiar el costo porque ya hay pagos registrados en este torneo.'