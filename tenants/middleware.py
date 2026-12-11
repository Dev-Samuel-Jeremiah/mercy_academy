"""
tenants/middleware.py
─────────────────────
SchoolMiddleware — attaches THE school to every request.

This installation serves a single school. The school is stored as one row in
tenants.Tenant (the name is historical: every record in the system still
carries a `tenant` link to it, which keeps existing data and queries intact).

On every request:
  1. Load the school (cached briefly).
  2. If none has been set up yet, show a setup page.
  3. Attach request.tenant and the thread-local used by the scoped managers.
  4. Sign out any account that belongs to a different school.
"""

import threading

from django.conf import settings
from django.contrib.auth import logout
from django.core.cache import cache
from django.shortcuts import redirect, render

_thread_local = threading.local()

SCHOOL_CACHE_KEY = 'school:pk'
SCHOOL_CACHE_TIMEOUT = 60  # seconds


def get_current_tenant():
    """Return the school bound to the current thread (usable in signals/models)."""
    return getattr(_thread_local, 'tenant', None)


def set_current_tenant(tenant):
    _thread_local.tenant = tenant


def clear_current_tenant():
    _thread_local.tenant = None


def get_school():
    """The school this installation runs.

    Normally there is exactly one row. If SCHOOL_CODE is set in .env, that
    school is used; otherwise the first one created.
    """
    from tenants.models import Tenant  # avoid circular import

    pk = cache.get(SCHOOL_CACHE_KEY)
    if pk:
        school = Tenant.objects.filter(pk=pk).first()
        if school is not None:
            return school
        cache.delete(SCHOOL_CACHE_KEY)

    qs = Tenant.objects.order_by('created_at')
    code = getattr(settings, 'SCHOOL_CODE', '')
    school = (qs.filter(subdomain=code).first() if code else None) or qs.first()
    if school is not None:
        cache.set(SCHOOL_CACHE_KEY, str(school.pk), SCHOOL_CACHE_TIMEOUT)
    return school


def forget_school():
    """Call after the school row is created or deleted."""
    cache.delete(SCHOOL_CACHE_KEY)


# Pages that work before the school has been set up.
_ALLOWED_BEFORE_SETUP = ('/static/', '/media/', '/admin/')
# Pages a user who must change their password can still reach.
_ALLOWED_WHILE_FORCED = ('/change-password/', '/logout/', '/static/', '/media/')


class TenantMiddleware:
    """
    Must be placed AFTER SessionMiddleware and AuthenticationMiddleware
    in MIDDLEWARE settings so request.user is available.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        school = get_school()
        request.tenant = school
        set_current_tenant(school)
        try:
            if school is None:
                if not request.path.startswith(_ALLOWED_BEFORE_SETUP):
                    return render(request, 'tenants/not_set_up.html', status=503)
            elif (request.user.is_authenticated and request.user.tenant_id
                    and request.user.tenant_id != school.pk):
                # An account from another school (e.g. left in a database
                # copied from the old multi-school platform) cannot use this one.
                logout(request)
                return redirect('users:staff_login')
            elif (request.user.is_authenticated
                    and getattr(request.user, 'must_change_password', False)
                    and not request.path.startswith(_ALLOWED_WHILE_FORCED)):
                # e.g. an admin account created with a temporary password
                return redirect('users:change_password')
            return self.get_response(request)
        finally:
            clear_current_tenant()
