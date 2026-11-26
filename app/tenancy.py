"""Helpers that keep each landlord/agency's data isolated (multi-tenant SaaS)."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect


def landlord_required(view):
    """Logged-in user who belongs to an agency. Sets request.agency."""
    @login_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_landlord:
            messages.info(request, 'That area is for landlords and agents. '
                                   'Create a landlord account to list properties.')
            return redirect('app:index')
        request.agency = request.user.agency
        return view(request, *args, **kwargs)
    return wrapper


def agency_admin_required(view):
    @landlord_required
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_agency_admin:
            messages.error(request, 'Only the workspace owner can do that.')
            return redirect('app:dashboard')
        return view(request, *args, **kwargs)
    return wrapper


def get_for_agency(request, model, **lookup):
    """get_object_or_404 that can never return another agency's record."""
    return get_object_or_404(model, agency=request.agency, **lookup)
