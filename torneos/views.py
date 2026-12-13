from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from mundocartas.decoradores import staff_requerido
from .forms import JuegoForm, TorneoForm
from django.db.models import ProtectedError
from django.utils import timezone
from .models import Juego, Torneo, MINUTOS_ANTES_PARA_INICIAR

@staff_requerido
def juego_lista(request):
    juegos = Juego.objects.all()
    return render(request, 'torneos/juego/lista.html', {'juegos': juegos})

@staff_requerido
def juego_crear(request):
    form = JuegoForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        form.save()
        messages.success(request, 'Juego creado correctamente.')
        return redirect('juego_lista')
    return render(request, 'torneos/juego/form.html', {'form': form, 'titulo': 'Nuevo juego'})

@staff_requerido
def juego_editar(request, pk):
    juego = get_object_or_404(Juego, pk=pk)
    form = JuegoForm(request.POST or None, request.FILES or None, instance=juego)
    if form.is_valid():
        form.save()
        messages.success(request, 'Juego actualizado correctamente.')
        return redirect('juego_lista')
    return render(request, 'torneos/juego/form.html', {'form': form, 'titulo': 'Editar juego'})

@staff_requerido
def juego_eliminar(request, pk):
    juego = get_object_or_404(Juego, pk=pk)
    if request.method == 'POST':
        try:
            juego.delete()
            messages.success(request, 'Juego eliminado correctamente.')
        except ProtectedError:
            messages.error(request, 'No se puede eliminar este juego porque tiene torneos creados con él.')
        return redirect('juego_lista')
    return render(request, 'torneos/juego/eliminar.html', {'juego': juego})

#torneo
def torneo_lista(request):
    torneos = Torneo.objects.select_related('juego')
    return render(request, 'torneos/torneo/lista.html', {'torneos': torneos})

def torneo_detalle(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    inscritos = torneo.inscripciones.filter(estado='activa').count()
    inscrito = request.user.is_authenticated and torneo.inscripciones.filter(
        usuario=request.user, estado='activa').exists()
    return render(request, 'torneos/torneo/detalle.html', {
        'torneo': torneo,
        'inscritos': inscritos,
        'cupos': torneo.cupo_maximo - inscritos,
        'inscrito': inscrito,
    })

@staff_requerido
def torneo_crear(request):
    form = TorneoForm(request.POST or None)
    if form.is_valid():
        form.save()
        messages.success(request, 'Torneo creado correctamente.')
        return redirect('torneo_lista')
    return render(request, 'torneos/torneo/form.html', {'form': form, 'titulo': 'Nuevo torneo'})

@staff_requerido
def torneo_editar(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    if torneo.estado != 'programado':
        messages.error(request, 'Solo puedes editar torneos programados.')
        return redirect('torneo_detalle', pk=torneo.pk)
    form = TorneoForm(request.POST or None, instance=torneo)
    if form.is_valid():
        form.save()
        messages.success(request, 'Torneo actualizado correctamente.')
        return redirect('torneo_lista')
    return render(request, 'torneos/torneo/form.html', {'form': form, 'titulo': 'Editar torneo'})

@staff_requerido
def torneo_cancelar(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    if torneo.estado != 'programado':
        messages.error(request, 'Solo puedes cancelar torneos programados.')
        return redirect('torneo_detalle', pk=torneo.pk)
    if request.method == 'POST':
        torneo.estado = 'cancelado'
        torneo.cancelado_el = timezone.now()
        torneo.save()
        messages.success(request, 'Torneo cancelado correctamente.')
        return redirect('torneo_lista')
    return render(request, 'torneos/torneo/cancelar.html', {'torneo': torneo})

@staff_requerido
def torneo_eliminar(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    if request.method == 'POST':
        try:
            torneo.delete()
            messages.success(request, 'Torneo eliminado correctamente.')
        except ProtectedError:
            if torneo.estado == 'cancelado':
                messages.error(request, 'No puedes eliminar un torneo que tiene inscripciones asociadas.')
            else:
                messages.error(request, 'No puedes eliminar un torneo que tiene inscripciones. Cancélalo en su lugar.')
            return redirect('torneo_detalle', pk=torneo.pk)
        return redirect('torneo_lista')
    return render(request, 'torneos/torneo/eliminar.html', {'torneo': torneo})

@staff_requerido
def torneo_iniciar(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    if torneo.estado != 'programado':
        messages.error(request, 'Solo puedes iniciar torneos programados.')
        return redirect('torneo_detalle', pk=torneo.pk)
    if not torneo.puede_iniciar():
        messages.error(request, f'Todavía no puedes iniciar este torneo. Podrás hacerlo {MINUTOS_ANTES_PARA_INICIAR} minutos antes de la hora programada.')
        return redirect('torneo_detalle', pk=torneo.pk)
    if request.method == 'POST':
        torneo.estado = 'en_progreso'
        torneo.iniciado_el = timezone.now()
        torneo.save()
        messages.success(request, 'Torneo iniciado correctamente.')
        return redirect('torneo_lista')
    return render(request, 'torneos/torneo/iniciar.html', {'torneo': torneo})

@staff_requerido
def torneo_finalizar(request, pk):
    torneo = get_object_or_404(Torneo, pk=pk)
    if torneo.estado != 'en_progreso':
        messages.error(request, 'Solo puedes finalizar torneos que están en progreso.')
        return redirect('torneo_detalle', pk=torneo.pk)
    if request.method == 'POST':
        torneo.estado = 'finalizado'
        torneo.finalizado_el = timezone.now()
        torneo.save()
        messages.success(request, 'Torneo finalizado correctamente.')
        return redirect('torneo_lista')
    return render(request, 'torneos/torneo/finalizar.html', {'torneo': torneo})