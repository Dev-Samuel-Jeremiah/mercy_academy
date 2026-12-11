"""
tenants/models.py
─────────────────
The school this installation runs.

There is one Tenant row: the school. Every record in the other apps links to
it through a `tenant` field (the name is historical, from when one server ran
many schools), which keeps existing data and queries working unchanged.
TenantMiddleware loads it for every request as request.tenant.
"""

import re
import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


def _slug_validator(value):
    if not re.match(r'^[a-z0-9][a-z0-9\-]{1,48}[a-z0-9]$', value):
        raise ValidationError(
            "The short code must be 3–50 lowercase letters, digits or hyphens, "
            "and must not start or end with a hyphen."
        )


class Tenant(models.Model):
    """The school."""

    SCHOOL_TYPE_CHOICES = [
        ('nursery',    'Nursery / Primary School'),
        ('secondary',  'Secondary / High School'),
        ('tertiary',   'Tertiary / Polytechnic'),
        ('vocational', 'Vocational / Technical'),
    ]

    # Identity
    id           = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name         = models.CharField(max_length=255,
                    help_text="Official school name, e.g. Sunshine Academy")
    subdomain    = models.CharField('short code', max_length=50, unique=True,
                    validators=[_slug_validator],
                    help_text="Short lowercase code for the school, e.g. 'sunshine'. "
                              "Used in file names and calendar feeds.")
    school_type  = models.CharField(max_length=20, choices=SCHOOL_TYPE_CHOICES,
                    default='secondary')

    # Contact
    email        = models.EmailField(help_text="The school's main email address")
    phone        = models.CharField(max_length=20, blank=True)
    address      = models.TextField(blank=True)
    state        = models.CharField(max_length=60, blank=True)
    country      = models.CharField(max_length=60, default='Nigeria')
    logo         = models.ImageField(upload_to='tenant_logos/', blank=True, null=True)
    motto        = models.CharField(max_length=255, blank=True,
                    help_text="School motto — shown under the logo on result "
                              "sheets and letterheads.")

    # Timestamps
    created_at   = models.DateTimeField(auto_now_add=True)
    updated_at   = models.DateTimeField(auto_now=True)

    # School settings
    timezone     = models.CharField(max_length=60, default='Africa/Lagos')
    currency     = models.CharField(max_length=3, default='NGN')
    term_system  = models.CharField(max_length=20, default='trimester',
                    choices=[('trimester','3 Terms'),('semester','2 Semesters')])

    class Meta:
        ordering = ['created_at']
        verbose_name = 'school'
        verbose_name_plural = 'school'

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)
        from tenants.middleware import forget_school
        forget_school()

    def delete(self, *args, **kwargs):
        out = super().delete(*args, **kwargs)
        from tenants.middleware import forget_school
        forget_school()
        return out

    @property
    def portal_url(self):
        """The portal's address, from SCHOOL_PORTAL_URL in .env (no trailing slash)."""
        return getattr(settings, 'SCHOOL_PORTAL_URL', 'http://localhost:8000').rstrip('/')
