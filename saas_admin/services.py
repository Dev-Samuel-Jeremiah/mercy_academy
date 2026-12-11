"""
saas_admin/services.py
──────────────────────
School tools: the sample-data sandbox, branding, the help centre and product
tours, data export, backups and restore, and campuses.

(The app keeps its historical name so its database tables and migrations stay
as they are; the multi-school platform features have been removed.)
"""
import io
import json
import logging
import random
import re
import uuid
import zipfile
from datetime import date, timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.html import escape

from tenants.models import Tenant

from .models import Article, Backup, Branding, Campus, DataExport, SampleRecord, Tour, TourSeen

log = logging.getLogger(__name__)


class PlatformError(ValueError):
    """A problem to show the user (kept under its old name for existing imports)."""


SchoolToolsError = PlatformError


def _email(to, subject, html):
    from communications.services import send_email
    return send_email(to, subject, html)


def school_admin_emails(tenant):
    from hr.services import admins_emails
    out = set(admins_emails(tenant))
    if tenant.email:
        out.add(tenant.email)
    return sorted(out)


# ─────────────────────────────────────────────────────────────────────────────
# F422 — sample data sandbox
# ─────────────────────────────────────────────────────────────────────────────

SAMPLE_FIRST = ['Adaeze', 'Chinedu', 'Fatima', 'Ibrahim', 'Ngozi', 'Tunde', 'Aisha', 'Emeka', 'Zainab', 'Segun',
                'Halima', 'Obinna', 'Bisola', 'Musa', 'Chiamaka', 'Kelechi', 'Amina', 'Yusuf', 'Funmi', 'Uche']
SAMPLE_LAST = ['Okafor', 'Bello', 'Adeyemi', 'Musa', 'Eze', 'Ogunleye', 'Danjuma', 'Nwosu', 'Abubakar', 'Ojo']
SAMPLE_SUBJECTS = ['Mathematics', 'English Language', 'Basic Science', 'Social Studies', 'Civic Education']


def _remember(tenant, obj):
    SampleRecord.objects.create(tenant=tenant, model=obj._meta.label, object_id=str(obj.pk))
    return obj


def load_sample_data(tenant, students_per_class=8):
    """Fill an empty school with a believable demo: classes, subjects, teachers, students, attendance."""
    from tenants.middleware import clear_current_tenant, set_current_tenant
    from users.models import Attendance, Class, Staff, Student, Subject, User
    if SampleRecord.objects.filter(tenant=tenant).exists():
        raise PlatformError('Sample data is already loaded.')
    set_current_tenant(tenant)
    rnd = random.Random(str(tenant.pk))
    try:
        with transaction.atomic():
            for n in SAMPLE_SUBJECTS:
                if not Subject.objects.filter(tenant=tenant, name=n).exists():
                    _remember(tenant, Subject.objects.create(tenant=tenant, name=n))
            teachers = []
            for i, (f, sname) in enumerate([('Grace', 'Okoro'), ('Daniel', 'Yakubu'), ('Bukola', 'Adeleke')]):
                u = _remember(tenant, User.objects.create_user(
                    username=f'demo.teacher{i + 1}', password=uuid.uuid4().hex, tenant=tenant, is_staff_user=True,
                    first_name=f, last_name=sname, email=''))
                teachers.append(_remember(tenant, Staff.objects.create(tenant=tenant, user=u, full_name=f'{f} {sname}',
                                                                       role='TEACHER')))
            n = 0
            for ci, cname in enumerate(['DEMO JSS 1A', 'DEMO JSS 2A', 'DEMO SSS 1A']):
                cls = _remember(tenant, Class.objects.create(tenant=tenant, name=cname, level=cname[5:10],
                                                             form_teacher=teachers[ci % len(teachers)]))
                for _ in range(students_per_class):
                    n += 1
                    first, last = rnd.choice(SAMPLE_FIRST), rnd.choice(SAMPLE_LAST)
                    adm = f'DEMO/{n:03d}'
                    u = _remember(tenant, User.objects.create_user(username=adm, password=uuid.uuid4().hex,
                                                                   tenant=tenant, is_student=True))
                    st = _remember(tenant, Student.objects.create(
                        tenant=tenant, user=u, full_name=f'{first} {last}', admission_number=adm, class_assigned=cls,
                        parent_name=f'Mr/Mrs {last}', parent_email=f'demo-parent-{n}@example.invalid'))
                    for d in range(1, 6):
                        day = timezone.localdate() - timedelta(days=d)
                        if day.weekday() < 5:
                            _remember(tenant, Attendance.objects.create(
                                tenant=tenant, student=st, school_class=cls, date=day,
                                status='P' if rnd.random() > 0.1 else 'A'))
    finally:
        clear_current_tenant()
    return SampleRecord.objects.filter(tenant=tenant).count()


def clear_sample_data(tenant):
    from django.apps import apps
    from tenants.middleware import clear_current_tenant, set_current_tenant
    order = ['users.Attendance', 'users.Student', 'users.Class', 'users.Staff', 'users.Subject', 'users.User']
    set_current_tenant(tenant)
    n = 0
    try:
        with transaction.atomic():
            recs = SampleRecord.objects.filter(tenant=tenant)
            labels = order + sorted(set(recs.values_list('model', flat=True)) - set(order))
            for label in labels:
                ids = list(recs.filter(model=label).values_list('object_id', flat=True))
                if not ids:
                    continue
                model = apps.get_model(label)
                manager = getattr(model, 'all_objects', None) or model._base_manager
                n += manager.filter(pk__in=ids).delete()[0]
            recs.delete()
    finally:
        clear_current_tenant()
    return n


def has_sample_data(tenant):
    return SampleRecord.objects.filter(tenant=tenant).exists()


# ─────────────────────────────────────────────────────────────────────────────
# F428 — branding
# ─────────────────────────────────────────────────────────────────────────────

HEX = re.compile(r'^#[0-9a-fA-F]{6}$')


def save_branding(tenant, data, favicon=None):
    b, _ = Branding.objects.get_or_create(tenant=tenant)
    for f in ('primary', 'accent'):
        v = (data.get(f) or '').strip()
        if v and not HEX.match(v):
            raise PlatformError('Colours must look like #1f6feb.')
        setattr(b, f, v)
    b.brand_name = (data.get('brand_name') or '').strip()[:80]
    b.login_message = (data.get('login_message') or '').strip()[:255]
    b.email_from_name = (data.get('email_from_name') or '').strip()[:80]
    b.hide_powered_by = bool(data.get('hide_powered_by'))
    if favicon:
        b.favicon = favicon
    b.save()
    return b


# ─────────────────────────────────────────────────────────────────────────────
# F432 help centre, F433 tours
# ─────────────────────────────────────────────────────────────────────────────

def render_body(text):
    """Very small, safe formatter for help articles: ## headings, - bullets, blank-line paragraphs."""
    out, bullets = [], []

    def flush():
        if bullets:
            out.append('<ul>' + ''.join(f'<li>{escape(b)}</li>' for b in bullets) + '</ul>')
            bullets.clear()
    for block in re.split(r'\n\s*\n', (text or '').strip()):
        for line in block.splitlines():
            s = line.strip()
            if s.startswith('- '):
                bullets.append(s[2:])
                continue
            flush()
            if s.startswith('## '):
                out.append(f'<h3>{escape(s[3:])}</h3>')
            elif s:
                out.append(f'<p>{escape(s)}</p>')
        flush()
    return ''.join(out)


def search_articles(q='', module=''):
    qs = Article.objects.filter(published=True)
    if q:
        for word in q.split()[:6]:
            qs = qs.filter(Q(title__icontains=word) | Q(body__icontains=word) | Q(summary__icontains=word))
    if module:
        qs = qs.filter(module=module)
    return qs


def tour_for(user, path):
    if not getattr(user, 'is_authenticated', False):
        return None
    seen = TourSeen.objects.filter(user=user).values_list('tour_id', flat=True)
    aud = ['ALL']
    if getattr(user, 'is_student', False):
        aud.append('STUDENT')
    elif getattr(user, 'is_staff_user', False) or user.is_superuser:
        aud.append('STAFF')
        if user.is_superuser:
            aud.append('ADMIN')
    for t in Tour.objects.filter(active=True, audience__in=aud).exclude(pk__in=seen).order_by('-path_prefix'):
        if path.startswith(t.path_prefix):
            return t
    return None


# ─────────────────────────────────────────────────────────────────────────────
# F435 export, F436 backup/restore
# ─────────────────────────────────────────────────────────────────────────────

def tenant_models():
    """Every installed model that carries a tenant FK (school data)."""
    from django.apps import apps
    out = []
    for m in apps.get_models():
        if m._meta.app_label in ('saas_admin', 'tenants', 'admin', 'sessions', 'contenttypes', 'auth'):
            continue
        if m._meta.label in ('security.UserSession',):      # live session keys never leave the server
            continue
        f = next((f for f in m._meta.fields if f.name == 'tenant'), None)
        if f is not None and getattr(f.related_model, '_meta', None) and f.related_model._meta.label == 'tenants.Tenant':
            out.append(m)
    return out


def _qs(model, tenant):
    return model._base_manager.filter(tenant=tenant)


def build_export(export):
    """A ZIP with one CSV per table of the school's data (files such as photos are not included)."""
    import csv
    from django.core.files.base import ContentFile
    tenant = export.tenant
    buf = io.BytesIO()
    counts = {}
    try:
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            for m in tenant_models():
                qs = _qs(m, tenant)
                n = qs.count()
                if not n:
                    continue
                fields = [f for f in m._meta.concrete_fields
                          if f.name not in ('password', 'term_password', 'parent_term_password')]
                s = io.StringIO()
                w = csv.writer(s)
                w.writerow([f.attname for f in fields])
                for row in qs.values_list(*[f.attname for f in fields]).iterator():
                    w.writerow(['' if v is None else v for v in row])
                z.writestr(f'{m._meta.app_label}/{m.__name__}.csv', s.getvalue())
                counts[m._meta.label] = n
            z.writestr('README.txt', f'Data export for {tenant.name}, {timezone.now():%d %B %Y %H:%M}.\n'
                                     f'One CSV file per table. Passwords are not included.\n')
        export.file.save(f'export-{tenant.subdomain}.zip', ContentFile(buf.getvalue()), save=False)
        export.size, export.tables, export.status = len(buf.getvalue()), counts, 'READY'
    except Exception as problem:
        log.exception('Export failed')
        export.status, export.error = 'FAILED', str(problem)[:255]
    export.finished_at = timezone.now()
    export.save()
    return export


def request_export(tenant, user):
    if DataExport.objects.filter(tenant=tenant, status='QUEUED').exists():
        raise PlatformError('An export is already being prepared.')
    ex = DataExport.objects.create(tenant=tenant, requested_by=user)
    from lms_project.tasks import run_in_background
    run_in_background(build_export, ex)
    return ex


def make_backup(tenant, kind='AUTO'):
    from django.core import serializers
    from django.core.files.base import ContentFile
    objs = []
    for m in tenant_models():
        objs.extend(_qs(m, tenant))
    from users.models import User
    users = list(User.objects.filter(tenant=tenant))
    data = serializers.serialize('json', users + objs)
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('backup.json', data)
    b = Backup(tenant=tenant, kind=kind, size=len(raw.getvalue()), rows=len(users) + len(objs))
    b.file.save(f'backup-{tenant.subdomain}-{timezone.now():%Y%m%d%H%M}.zip', ContentFile(raw.getvalue()), save=False)
    b.save()
    keep = Backup.objects.filter(tenant=tenant, kind='AUTO').order_by('-created_at')[14:]
    for old in keep:
        old.file.delete(save=False)
        old.delete()
    return b


def restore_backup(backup, dry_run=True):
    """
    Put back rows from a backup that no longer exist (e.g. records deleted by mistake). Rows still present are left
    untouched, so this never overwrites newer changes. Returns {'missing': n, 'restored': n, 'failed': n}.
    """
    from django.core import serializers
    with backup.file.open('rb') as fh, zipfile.ZipFile(fh) as z:
        data = z.read('backup.json').decode()
    missing, restored, failed = 0, 0, 0
    items = list(serializers.deserialize('json', data))
    for obj in items:
        model = type(obj.object)
        if model._base_manager.filter(pk=obj.object.pk).exists():
            continue
        missing += 1
        if dry_run:
            continue
        try:
            with transaction.atomic():
                obj.save()
            restored += 1
        except Exception:
            failed += 1
    if not dry_run:
        backup.restored_at = timezone.now()
        backup.restore_note = f'{restored} restored, {failed} failed'
        backup.save(update_fields=['restored_at', 'restore_note'])
    return {'missing': missing, 'restored': restored, 'failed': failed}


# ─────────────────────────────────────────────────────────────────────────────
# F440 — campuses
# ─────────────────────────────────────────────────────────────────────────────

def campus_summary(tenant):
    from users.models import ENROLLED_STATUSES, Student
    rows = []
    for c in Campus.objects.filter(tenant=tenant).prefetch_related('classes', 'staff'):
        ids = list(c.classes.values_list('pk', flat=True))
        rows.append({'campus': c, 'classes': len(ids), 'staff': c.staff.count(),
                     'students': Student._base_manager.filter(tenant=tenant, class_assigned_id__in=ids,
                                                              status__in=ENROLLED_STATUSES).count()})
    return rows


def campus_class_ids(request):
    """Class ids for the campus picked in the session (None = all campuses)."""
    cid = request.session.get('campus_id')
    if not cid:
        return None
    c = Campus.objects.filter(tenant=request.tenant, pk=cid).first()
    return list(c.classes.values_list('pk', flat=True)) if c else None


def assign_class(campus, cls):
    for other in cls.campuses.exclude(pk=campus.pk):
        other.classes.remove(cls)
    campus.classes.add(cls)


# ─────────────────────────────────────────────────────────────────────────────
# Nightly job: a fresh backup of the school
# ─────────────────────────────────────────────────────────────────────────────

def nightly():
    out = {'backups': 0}
    for t in Tenant.objects.all():
        try:
            make_backup(t)
            out['backups'] += 1
        except Exception:
            log.exception('Nightly backup failed for %s', t.name)
    return out


def date_or(raw, default=None):
    try:
        return date.fromisoformat(raw or '')
    except ValueError:
        return default


def to_json(v):
    return json.dumps(v, default=str)
