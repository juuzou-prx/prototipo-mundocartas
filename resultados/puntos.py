
from django.db.models import Q
from inscripciones.models import Inscripcion

# Para cambiar cuantos puntos se ganan, solo se modifican estos valores:
PUNTOS_POR_INSCRIPCION = 5                   
PUNTOS_POR_POSICION = {1: 30, 2: 20, 3: 10}  


def puntos_de_posicion(posicion):
    return PUNTOS_POR_POSICION.get(posicion, 0)


def inscripciones_validas():
    """Inscripciones que dan puntos: activas, con asistencia registrada,
    en torneos no cancelados y con el pago al dia (o torneo gratuito)."""
    return (Inscripcion.objects
            .filter(estado='activa', asistencia__participo=True)
            .exclude(torneo__estado='cancelado')
            .filter(Q(pago__estado='pagado') | Q(torneo__costo=0)))