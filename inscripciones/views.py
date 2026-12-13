import time
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from mundocartas.decoradores import staff_requerido
from django.urls import reverse
from django.utils import timezone
from transbank.common.integration_type import IntegrationType
from transbank.common.options import WebpayOptions
from transbank.webpay.webpay_plus.transaction import Transaction
from torneos.models import Torneo
from .models import Inscripcion, Pago, Asistencia
from django.db import transaction
import logging
from django.views.decorators.http import require_POST

logger = logging.getLogger(__name__)

@login_required
def inscribirse(request, torneo_id):
    if request.method == 'POST':
        with transaction.atomic():
            torneo = get_object_or_404(Torneo.objects.select_for_update(), pk=torneo_id)
            en_progreso = torneo.estado == 'en_progreso'
            if not torneo.esta_abierto():
                messages.error(request, 'Este torneo no admite inscripciones.')
            elif torneo.inscripciones.filter(estado='activa').count() >= torneo.cupo_maximo:
                messages.error(request, 'El cupo de este torneo está lleno.')
            else:
                insc, creada = Inscripcion.objects.get_or_create(
                    usuario=request.user, torneo=torneo,
                    defaults={'unido_en_progreso': en_progreso})
                if creada:
                    messages.success(request, 'Te inscribiste correctamente.')
                elif insc.estado == 'cancelada':
                    insc.estado = 'activa'
                    insc.unido_en_progreso = en_progreso
                    insc.save()
                    messages.success(request, 'Te inscribiste correctamente.')
                else:
                    messages.info(request, 'Ya estás inscrito en este torneo.')
    return redirect('torneo_detalle', pk=torneo_id)

@login_required
def mis_inscripciones(request):
    inscripciones = Inscripcion.objects.filter(
        usuario=request.user, estado='activa'
    ).select_related('torneo__juego')
    return render(request, 'inscripciones/mis_inscripciones.html', {'inscripciones': inscripciones})

def motivo_no_cancelable(inscripcion):
    if not inscripcion.torneo.esta_abierto():
        return 'Solo puedes cancelar inscripciones de torneos programados o en progreso.'
    if Asistencia.objects.filter(inscripcion=inscripcion, participo=True).exists():
        return 'No puedes cancelar: tu asistencia ya fue registrada.'
    return None

@login_required
def cancelar_inscripcion(request, pk):
    inscripcion = get_object_or_404(Inscripcion, pk=pk, usuario=request.user, estado='activa')
    motivo = motivo_no_cancelable(inscripcion)
    if motivo:
        messages.error(request, motivo)
        return redirect('mis_inscripciones')
    if request.method == 'POST':
        inscripcion.estado = 'cancelada'
        inscripcion.fecha_cancelacion = timezone.now()
        inscripcion.cancelada_en_progreso = inscripcion.torneo.estado == 'en_progreso'
        inscripcion.save()
        messages.success(request, 'Tu inscripción fue cancelada.')
        return redirect('mis_inscripciones')
    return render(request, 'inscripciones/cancelar_inscripcion.html', {'inscripcion': inscripcion})

def obtener_pago(inscripcion):
    costo = inscripcion.torneo.costo
    pago, _ = Pago.objects.get_or_create(inscripcion=inscripcion, defaults={'monto':costo})
    if pago.estado == 'pendiente' and pago.monto != costo:
        pago.monto = costo
        pago.save()
    return pago

@staff_requerido
def lista_inscritos(request, torneo_id):
    torneo = get_object_or_404(Torneo, pk=torneo_id)
    activas = torneo.inscripciones.filter(estado='activa')
    for i in activas:
        obtener_pago(i)
        Asistencia.objects.get_or_create(inscripcion=i)
    inscripciones = activas.select_related('usuario', 'pago', 'asistencia')
    cancelados = torneo.inscripciones.filter(estado='cancelada').select_related(
        'usuario', 'pago').order_by('-fecha_cancelacion')
    return render(request, 'inscripciones/lista_inscritos.html', {
        'titulo': 'Jugadores inscritos',
        'torneo': torneo,
        'inscripciones': inscripciones,
        'cancelados': cancelados,
    })

def _webpay_transaction():
    if not settings.WEBPAY_COMMERCE_CODE or not settings.WEBPAY_API_KEY:
        raise ImproperlyConfigured("Faltan WEBPAY_COMMERCE_CODE o WEBPAY_API_KEY en el .env")
    ambiente = IntegrationType.LIVE if settings.WEBPAY_ENV == 'LIVE' else IntegrationType.TEST
    options = WebpayOptions(
        commerce_code=settings.WEBPAY_COMMERCE_CODE,
        api_key=settings.WEBPAY_API_KEY,
        integration_type=ambiente,
    )
    return Transaction(options)


@login_required
@require_POST
def iniciar_pago(request, inscripcion_id):
    inscripcion = get_object_or_404(Inscripcion, pk=inscripcion_id, usuario=request.user, estado='activa')
    if not inscripcion.torneo.esta_abierto():
        messages.error(request, 'Solo puedes pagar inscripciones de torneos programados o en progreso.')
        return redirect('mis_inscripciones')
    pago = obtener_pago(inscripcion)
    if pago.estado == 'pagado':
        messages.info(request, 'Esta inscripción ya está pagada.')
        return redirect('mis_inscripciones')
    if pago.monto <= 0:
        messages.info(request, 'Este torneo no tiene costo de inscripción.')
        return redirect('mis_inscripciones')
    buy_order = f"i{inscripcion.id}-{int(time.time())}"
    return_url = request.build_absolute_uri(reverse('pago_exitoso'))
    try:
        response = _webpay_transaction().create(
            buy_order=buy_order,
            session_id=str(request.user.id),
            amount=pago.monto,
            return_url=return_url,
        )
    except Exception:
        logger.exception('Error al iniciar el pago de la inscripcion %s', inscripcion.id)
        messages.error(request, 'No pudimos iniciar el pago. Inténtalo de nuevo más tarde.')
        return redirect('mis_inscripciones')
    pago.buy_order = buy_order
    pago.token = response['token']
    pago.save()
    return redirect(f"{response['url']}?token_ws={response['token']}")


@login_required
def pago_exitoso(request):
    if request.GET.get('TBK_TOKEN'):
        messages.warning(request, 'Cancelaste el pago.')
        return redirect('mis_inscripciones')
    token = request.GET.get('token_ws')
    if not token:
        messages.error(request, 'No se recibió la información del pago.')
        return redirect('mis_inscripciones')
    pago = Pago.objects.filter(token=token, inscripcion__usuario=request.user).first()
    if pago is None:
        messages.error(request, 'No encontramos este pago.')
        return redirect('mis_inscripciones')
    if pago.estado == 'pagado':
        messages.info(request, 'Este pago ya fue procesado.')
        return redirect('mis_inscripciones')
    try:
        response = _webpay_transaction().commit(token)
    except Exception:
        logger.exception('Error al confirmar el pago %s', pago.id)
        messages.error(request, 'No pudimos confirmar tu pago. Si te cobraron, habla con un administrador.')
        return redirect('mis_inscripciones')
    if (response.get('status') != 'AUTHORIZED'
            or response.get('buy_order') != pago.buy_order
            or response.get('amount') != pago.monto):
        logger.warning('Pago %s no valido. Respuesta de Transbank: %s', pago.id, response)
        messages.error(request, 'El pago no fue autorizado.')
        return redirect('mis_inscripciones')
    pago.estado = 'pagado'
    pago.fecha_pago = timezone.now()
    pago.metodo = 'webpay'
    pago.authorization_code = response.get('authorization_code', '')
    pago.save()
    return render(request, 'inscripciones/pago_exitoso.html', {'pago': pago, 'response': response})

@staff_requerido
def cambiar_pago(request, pago_id):
    pago = get_object_or_404(Pago, pk=pago_id)
    torneo_id = pago.inscripcion.torneo_id
    if request.method == 'POST':
        if pago.estado == 'pendiente':
            nota = request.POST.get('nota', '').strip()
            if not nota:
                messages.error(request, 'Escribe cómo se pagó (por ejemplo: efectivo) para registrar el pago.')
                return redirect('lista_inscritos', torneo_id=torneo_id)
            pago.estado = 'pagado'
            pago.fecha_pago = timezone.now()
            pago.registrado_por = request.user
            pago.metodo = 'manual'
            pago.nota = nota[:200]
            messages.success(request, 'Pago registrado como pagado.')
        elif pago.metodo == 'webpay':
            messages.error(request, 'No puedes revertir un pago hecho con Webpay.')
            return redirect('lista_inscritos', torneo_id=torneo_id)
        else:
            pago.estado = 'pendiente'
            pago.fecha_pago = None
            pago.registrado_por = None
            pago.revertido_por = request.user
            pago.fecha_reversion = timezone.now()
            messages.info(request, 'Pago marcado como pendiente.')
        pago.save()
    return redirect('lista_inscritos', torneo_id=torneo_id)

@staff_requerido
def cambiar_participacion(request, asistencia_id):
    asistencia = get_object_or_404(Asistencia, pk=asistencia_id)
    torneo = asistencia.inscripcion.torneo
    if torneo.estado not in ('en_progreso', 'finalizado'):
        messages.error(request, 'Solo puedes marcar la asistencia en torneos en progreso o finalizados.')
        return redirect('lista_inscritos', torneo_id=torneo.pk)
    if request.method == 'POST':
        asistencia.participo = not asistencia.participo
        asistencia.fecha_registro = timezone.now() if asistencia.participo else None
        asistencia.save()
        messages.success(request, 'Participación actualizada.')
    return redirect('lista_inscritos', torneo_id=torneo.pk)    