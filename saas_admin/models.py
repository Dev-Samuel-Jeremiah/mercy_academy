"""
saas_admin/models.py
────────────────────
School tools that sit beside the school's own records: sample data, branding,
the help centre and product tours, data exports, backups and campuses.

(The app keeps its historical name so its tables and migrations stay as they
are. The multi-school platform models were removed in migration 0002.)
"""
import uuid

from django.conf import settings
from django.db import models

USER = settings.AUTH_USER_MODEL
TENANT = 'tenants.Tenant'


def _private():
    from users.models import PrivateStorage
    return PrivateStorage()


def _upload(instance, filename):
    import os
    ext = os.path.splitext(filename)[1].lower()[:8]
    return f"platform/{instance.__class__.__name__.lower()}/{uuid.uuid4().hex}{ext}"


# ─────────────────────────────────────────────────────────────────────────────
# F422 sample data
# ─────────────────────────────────────────────────────────────────────────────

class SampleRecord(models.Model):
    """Remembers every row the sample-data sandbox created, so it can all be removed again."""
    tenant = models.ForeignKey(TENANT, on_delete=models.CASCADE, related_name='sample_records')
    model = models.CharField(max_length=80, help_text='app_label.ModelName')
    object_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)


# ─────────────────────────────────────────────────────────────────────────────
# F428 branding
# ─────────────────────────────────────────────────────────────────────────────

class Branding(models.Model):
    tenant = models.OneToOneField(TENANT, on_delete=models.CASCADE, related_name='branding')
    brand_name = models.CharField(max_length=80, blank=True, help_text='Shown in the portal instead of "Techmiary"')
    primary = models.CharField(max_length=7, blank=True, help_text='e.g. #1f6feb')
    accent = models.CharField(max_length=7, blank=True)
    favicon = models.ImageField(upload_to='tenant_branding/', blank=True, null=True)
    login_message = models.CharField(max_length=255, blank=True)
    email_from_name = models.CharField(max_length=80, blank=True)
    hide_powered_by = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)


# ─────────────────────────────────────────────────────────────────────────────
# F432 help centre, F433 tours
# ─────────────────────────────────────────────────────────────────────────────

class Article(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    category = models.CharField(max_length=60, default='Getting started')
    module = models.CharField(max_length=40, blank=True, help_text='URL prefix it helps with, e.g. finance')
    summary = models.CharField(max_length=255, blank=True)
    body = models.TextField(help_text='Plain text; blank lines start new paragraphs, lines starting "- " are '
                                      'bullets, lines starting "## " are headings')
    published = models.BooleanField(default=True)
    views = models.PositiveIntegerField(default=0)
    helpful_yes = models.PositiveIntegerField(default=0)
    helpful_no = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['category', 'title']

    def __str__(self):
        return self.title


class Tour(models.Model):
    key = models.SlugField(max_length=60, unique=True)
    title = models.CharField(max_length=120)
    path_prefix = models.CharField(max_length=120, help_text='Shown on pages whose path starts with this, e.g. '
                                                            '/library/desk/')
    steps = models.JSONField(default=list, help_text='[{"title": "...", "text": "..."}, …]')
    audience = models.CharField(max_length=8, choices=[('STAFF', 'Staff'), ('ADMIN', 'Administrators'),
                                                       ('STUDENT', 'Students'), ('ALL', 'Everyone')],
                                default='STAFF')
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ['path_prefix']

    def __str__(self):
        return self.title


class TourSeen(models.Model):
    tour = models.ForeignKey(Tour, on_delete=models.CASCADE, related_name='seen')
    user = models.ForeignKey(USER, on_delete=models.CASCADE, related_name='+')
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('tour', 'user')


# ─────────────────────────────────────────────────────────────────────────────
# F435 export, F436 backups, F440 campuses
# ─────────────────────────────────────────────────────────────────────────────

class DataExport(models.Model):
    STATUSES = [('QUEUED', 'Queued'), ('READY', 'Ready'), ('FAILED', 'Failed')]
    tenant = models.ForeignKey(TENANT, on_delete=models.CASCADE, related_name='platform_exports')
    requested_by = models.ForeignKey(USER, on_delete=models.SET_NULL, null=True, related_name='+')
    status = models.CharField(max_length=6, choices=STATUSES, default='QUEUED')
    file = models.FileField(upload_to=_upload, storage=_private, blank=True)
    size = models.PositiveBigIntegerField(default=0)
    tables = models.JSONField(default=dict)
    error = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']


class Backup(models.Model):
    tenant = models.ForeignKey(TENANT, on_delete=models.CASCADE, related_name='backups')
    kind = models.CharField(max_length=6, choices=[('AUTO', 'Nightly'), ('MANUAL', 'On request')], default='AUTO')
    file = models.FileField(upload_to=_upload, storage=_private, blank=True)
    size = models.PositiveBigIntegerField(default=0)
    rows = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    restored_at = models.DateTimeField(null=True, blank=True)
    restore_note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ['-created_at']


class Campus(models.Model):
    tenant = models.ForeignKey(TENANT, on_delete=models.CASCADE, related_name='campuses')
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=10, blank=True)
    address = models.CharField(max_length=255, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    head = models.ForeignKey('users.Staff', on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    classes = models.ManyToManyField('users.Class', blank=True, related_name='campuses')
    staff = models.ManyToManyField('users.Staff', blank=True, related_name='campuses')
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ['name']
        unique_together = ('tenant', 'name')

    def __str__(self):
        return self.name
