from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def staff_requerido(vista):
    """Único mecanismo de permisos del proyecto: el Staff status (is_staff) de Django.
    Sin sesión -> login del proyecto. Con sesión pero sin ser staff -> página 403."""
    @wraps(vista)
    def envoltura(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path())
        if not request.user.is_staff:
            raise PermissionDenied
        return vista(request, *args, **kwargs)
    return envoltura
