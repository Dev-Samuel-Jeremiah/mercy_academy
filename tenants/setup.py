"""
tenants/setup.py
────────────────
First-run setup for the single school: create the school record, its first
administrator, and a current academic session and term.

Used by `python manage.py setup_school`.
"""
import logging
from datetime import date

from django.db import transaction
from django.utils.text import slugify

from tenants.middleware import clear_current_tenant, forget_school, set_current_tenant
from tenants.models import Tenant

log = logging.getLogger(__name__)

ADMIN_PERMISSIONS = (
    'can_generate_password', 'can_create_staff', 'can_manage_students', 'can_manage_exams',
    'can_view_all_exams', 'can_enter_scores', 'can_view_all_results', 'can_publish_results',
    'can_access_finance', 'can_approve_payments', 'can_access_hostel', 'can_manage_boarders',
    'can_send_messages', 'can_mark_attendance', 'can_access_inventory',
)


class SetupError(ValueError):
    pass


def short_code_for(name):
    code = slugify(name)[:50].strip('-')
    if len(code) < 3:
        code = (code + '-school')[:50]
    return code


def create_school(name, email, code='', **details):
    """Create the school. Refuses if one already exists."""
    if Tenant.objects.exists():
        raise SetupError(f'The school is already set up ({Tenant.objects.first().name}).')
    name = (name or '').strip()
    if not name:
        raise SetupError('Give the school a name.')
    school = Tenant(name=name, email=(email or '').strip(), subdomain=(code or short_code_for(name)).lower(),
                    **{k: v for k, v in details.items() if v})
    school.save()      # runs full_clean(), so a bad email or code raises ValidationError
    forget_school()
    return school


def create_admin(school, username, password, full_name='', email='', must_change_password=False):
    """The school's first administrator: full access in the portal and in /admin/."""
    from users.models import Staff, User

    username = (username or '').strip()
    if not username:
        raise SetupError('Give the administrator a username.')
    if User.objects.filter(tenant=school, username=username).exists():
        raise SetupError(f'There is already a user called "{username}".')
    first, last = ((full_name or '').strip().split(' ', 1) + [''])[:2]
    set_current_tenant(school)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                username=username, password=password, email=(email or '').strip(), first_name=first, last_name=last,
                tenant=school, is_staff_user=True,
                # In this app is_superuser means "full access in the school"; is_staff opens /admin/.
                is_superuser=True, is_staff=True, must_change_password=must_change_password,
            )
            Staff.objects.create(tenant=school, user=user, full_name=(full_name or username).strip(), role='ADMIN',
                                 **{p: True for p in ADMIN_PERMISSIONS})
    finally:
        clear_current_tenant()
    return user


def seed_calendar(school, today=None):
    """A current session (Sept–July) and its first term, if the school has none."""
    from academics.models import AcademicSession, Term

    today = today or date.today()
    start_year = today.year if today.month >= 9 else today.year - 1
    set_current_tenant(school)
    try:
        if AcademicSession.objects.filter(tenant=school).exists():
            return None
        session = AcademicSession.objects.create(
            tenant=school, name=f'{start_year}/{start_year + 1}', is_active=True,
            start_date=date(start_year, 9, 1), end_date=date(start_year + 1, 7, 31))
        Term.objects.create(tenant=school, session=session, name='1st Term', is_active=True,
                            start_date=date(start_year, 9, 1), end_date=date(start_year, 12, 15))
        return session
    except Exception:   # never let a calendar problem stop setup
        log.exception('Could not create the first session and term')
        return None
    finally:
        clear_current_tenant()
