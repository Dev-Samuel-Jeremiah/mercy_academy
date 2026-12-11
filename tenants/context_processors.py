"""
tenants/context_processors.py
Makes the school available to every template as `tenant`.
"""


def tenant_context(request):
    return {'tenant': getattr(request, 'tenant', None)}
