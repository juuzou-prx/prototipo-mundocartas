
from django.db.models import Q
from inscripciones.models import Inscripcion

# Para cambiar cuantos puntos se ganan, solo se modifican estos valores:
PUNTOS_POR_INSCRIPCION = 5                   
PUNTOS_POR_POSICION = {1: 35, 2: 25, 3: 20, 4: 15, 5: 10, 6: 8, 7: 5, 8: 2,}  


def puntos_de_posicion(posicion):
    return PUNTOS_POR_POSICION.get(posicion, 0)


def inscripciones_validas():
    """Inscripciones que dan puntos: activas, con asistencia registrada,
    en torneos no cancelados y con el pago al dia (o torneo gratuito)."""
    return (Inscripcion.objects
            .filter(estado='activa', asistencia__participo=True)
            .exclude(torneo__estado='cancelado')
            .filter(Q(pago__estado='pagado') | Q(torneo__costo=0)))

def motivo_no_valida(inscripcion):
    """Explica por que una inscripcion NO suma puntos (None si suma).
    Mantener identica a inscripciones_validas(): son las mismas reglas."""
    if inscripcion.estado != 'activa':
        return 'La inscripción fue cancelada'
    if inscripcion.torneo.estado == 'cancelado':
        return 'El torneo fue cancelado'
    asistencia = getattr(inscripcion, 'asistencia', None)
    if asistencia is None or not asistencia.participo:
        return 'No tiene asistencia registrada'
    pago = getattr(inscripcion, 'pago', None)
    if inscripcion.torneo.costo > 0 and (pago is None or pago.estado != 'pagado'):
        return 'El pago está pendiente'
    return None