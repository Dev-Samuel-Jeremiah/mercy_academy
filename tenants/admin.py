"""
tenants/admin.py
The school's own record. There is only one; it cannot be deleted here.
"""
from django.contrib import admin

from .models import Tenant


@admin.register(Tenant)
class TenantAdmin(admin.ModelAdmin):
    list_display = ('name', 'subdomain', 'email', 'phone', 'state', 'created_at')
    readonly_fields = ('id', 'created_at', 'updated_at', 'portal_url')
    fieldsets = (
        ('School', {'fields': (
            'id', 'name', 'subdomain', 'logo', 'motto',
            'school_type', 'state', 'country', 'address',
        )}),
        ('Contact', {'fields': ('email', 'phone')}),
        ('Settings', {'fields': ('timezone', 'currency', 'term_system')}),
        ('Meta', {'fields': ('created_at', 'updated_at', 'portal_url')}),
    )

    def has_add_permission(self, request):
        # One school per installation: add it with `python manage.py setup_school`.
        return not Tenant.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False
