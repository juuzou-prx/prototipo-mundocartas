from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from mundocartas.decoradores import staff_requerido
from .forms import JuegoForm, TorneoForm
from django.db.models import ProtectedError
from django.utils import timezone
from .models import Juego, Torneo, MINUTOS_ANTES_PARA_INICIAR

from django.db.models import Sum
from inscripciones.models import Inscripcion, Pago

from django.db.models import Count, Q
from recompensas.models import Recompensa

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

#FILTRO
ESTADOS_FILTRO = [
    ('', 'Activos'),
    ('programado', 'Programados'),
    ('en_progreso', 'En progreso'),
    ('finalizado', 'Finalizados'),
    ('todos', 'Todos'),
]

def enlace_filtro(request, **cambios):
    parametros = request.GET.copy()
    for clave, valor in cambios.items():
        if valor:
            parametros[clave] = valor
        else:
            parametros.pop(clave, None)
    texto = parametros.urlencode()
    return '?' + texto if texto else '?'

#torneo
def torneo_lista(request):
    estados = list(ESTADOS_FILTRO)
    if request.user.is_staff:
        estados.append(('cancelado', 'Cancelados'))

    estado = request.GET.get('estado', '')
    if estado not in [valor for valor, _ in estados]:
        estado = ''
    juego = request.GET.get('juego', '')
    if not juego.isdigit():
        juego = ''
    orden = 'antiguo' if request.GET.get('orden') == 'antiguo' else 'reciente'

    torneos = Torneo.objects.select_related('juego')
    if estado == 'todos':
        torneos = torneos.exclude(estado='cancelado')
    elif estado:
        torneos = torneos.filter(estado=estado)
    else:
        torneos = torneos.filter(estado__in=['programado', 'en_progreso'])
    if juego:
        torneos = torneos.filter(juego_id=juego)
    if orden == 'antiguo':
        torneos = torneos.order_by('fecha', 'hora')
    else:
        torneos = torneos.order_by('-fecha', '-hora')

    filtros_estado = [
        {'texto': texto, 'activo': valor == estado, 'url': enlace_filtro(request, estado=valor)}
        for valor, texto in estados
    ]
    filtros_juego = [
        {'texto': 'Todos', 'activo': juego == '', 'url': enlace_filtro(request, juego='')}
    ] + [
        {'texto': j.nombre, 'activo': str(j.pk) == juego, 'url': enlace_filtro(request, juego=str(j.pk))}
        for j in Juego.objects.all()
    ]
    filtros_orden = [
        {'texto': 'Más recientes primero', 'activo': orden == 'reciente', 'url': enlace_filtro(request, orden='')},
        {'texto': 'Más antiguos primero', 'activo': orden == 'antiguo', 'url': enlace_filtro(request, orden='antiguo')},
    ]
    return render(request, 'torneos/torneo/lista.html', {
        'torneos': torneos,
        'filtros_estado': filtros_estado,
        'filtros_juego': filtros_juego,
        'filtros_orden': filtros_orden,
    })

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

@staff_requerido
def estadisticas_torneos(request):
    torneos = Torneo.objects.filter(estado='finalizado').select_related('juego').order_by('-fecha', '-hora')
    return render(request, 'torneos/torneo/estadisticas_seleccion.html', {'torneos': torneos})


@staff_requerido
def estadisticas_torneo(request, pk):
    torneo = get_object_or_404(Torneo.objects.select_related('juego'), pk=pk, estado='finalizado')
    inscripciones = Inscripcion.objects.filter(torneo=torneo)
    activas = inscripciones.filter(estado='activa')
    n_activas = activas.count()

    participaron = activas.filter(asistencia__participo=True).count()
    pagados = Pago.objects.filter(inscripcion__in=activas, estado='pagado')
    webpay = pagados.filter(metodo='webpay').count()
    manual = pagados.filter(metodo='manual').count()
    recaudado = Pago.objects.filter(inscripcion__torneo=torneo, estado='pagado').aggregate(total=Sum('monto'))['total'] or 0

    datos = {
        'activos': n_activas,
        'canceladas': inscripciones.filter(estado='cancelada').count(),
        'tarde': activas.filter(unido_en_progreso=True).count(),
        'participaron': participaron,
        'no_se_presentaron': n_activas - participaron,
        'webpay': webpay,
        'manual': manual,
        'sin_costo': n_activas if torneo.costo == 0 else 0,
        'pendientes': 0 if torneo.costo == 0 else n_activas - webpay - manual,
        'recaudado': recaudado,
        'cupo_maximo': torneo.cupo_maximo,
        'cupos_libres': max(torneo.cupo_maximo - n_activas, 0),
    }
    return render(request, 'torneos/torneo/estadisticas_torneo.html', {'torneo': torneo, 'datos': datos})

@staff_requerido
def estadisticas_generales(request):
    juegos = Juego.objects.annotate(
        inscritos=Count(
            'torneos__inscripciones',
            filter=Q(torneos__inscripciones__estado='activa') & ~Q(torneos__estado='cancelado'),
            distinct=True,
        ),
        total_torneos=Count('torneos', filter=~Q(torneos__estado='cancelado'), distinct=True),
    ).order_by('-inscritos', 'nombre')

    dias = [0] * 7  # lunes a domingo
    for fecha in Torneo.objects.exclude(estado='cancelado').values_list('fecha', flat=True):
        dias[fecha.weekday()] += 1

    datos = {
        'juegos': [j.nombre for j in juegos],
        'inscritos': [j.inscritos for j in juegos],
        'torneos': [j.total_torneos for j in juegos],
        'dias': dias,
    }

    top_recompensas = (
        Recompensa.objects.annotate(total=Count('canjes'))
        .filter(total__gt=0)
        .order_by('-total', 'nombre')[:8]
    )
    datos['recompensas'] = [r.nombre for r in top_recompensas]
    datos['canjes'] = [r.total for r in top_recompensas]

    de_finalizados = Inscripcion.objects.filter(estado='activa', torneo__estado='finalizado')
    participaron = de_finalizados.filter(asistencia__participo=True).count()
    datos['asistencia'] = [participaron, de_finalizados.count() - participaron]

    mas_popular = juegos[0] if juegos and juegos[0].inscritos > 0 else None
    return render(
        request,
        'torneos/torneo/estadisticas_generales.html',
        {'datos': datos, 'mas_popular': mas_popular},
    )