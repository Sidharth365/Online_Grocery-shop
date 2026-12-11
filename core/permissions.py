from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def shopkeeper_required(view_func):
    """Allow only signed-in shopkeepers/staff. Customers get a 403."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        user = request.user
        if not (user.is_shopkeeper or user.is_staff):
            raise PermissionDenied("This area is restricted to the store owner.")
        return view_func(request, *args, **kwargs)

    return _wrapped
