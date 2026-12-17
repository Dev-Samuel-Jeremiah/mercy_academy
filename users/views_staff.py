"""
users/views_staff.py
────────────────────
"All staff" for administrators (every staff member's details, downloadable
as an Excel sheet) and "My profile", where staff keep their own details and
photo up to date and change their own password.
"""
from collections import defaultdict
from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render

from lms_project import export

from .models import Class, Staff, StaffSubjectClass
from .views_profile import can_manage

COLUMNS = ['Name', 'Username', 'Role', 'Job title', 'Department', 'Gender', 'Phone', 'Email',
           'Date of birth', 'Date joined', 'Qualification', 'State of origin', 'Address',
           'Emergency contact', 'Emergency phone', 'Form class', 'Subjects taught', 'Account']

# What staff may fill in about themselves on "My profile".
OWN_TEXT = {'phone': 20, 'address': 255, 'qualification': 150, 'state_of_origin': 60,
            'emergency_name': 120, 'emergency_phone': 20}


def _date(raw):
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def _staff_rows(request):
    from hr.models import StaffRecord
    staff = Staff.objects.filter(tenant=request.tenant).select_related('user').order_by('full_name')
    q = (request.GET.get('q') or '').strip()
    if q:
        staff = staff.filter(Q(full_name__icontains=q) | Q(user__username__icontains=q) |
                             Q(user__email__icontains=q) | Q(record__phone__icontains=q) |
                             Q(record__job_title__icontains=q))
    role = request.GET.get('role') or ''
    if role in dict(Staff.ROLE_CHOICES):
        staff = staff.filter(role=role)
    status = request.GET.get('status') or 'active'
    if status == 'active':
        staff = staff.filter(user__is_active=True)
    elif status == 'inactive':
        staff = staff.filter(user__is_active=False)
    staff = list(staff)
    records = {r.staff_id: r for r in StaffRecord.objects.filter(staff__in=staff).select_related('department')}
    forms = defaultdict(list)
    for staff_id, name in Class.objects.filter(form_teachers__in=staff).order_by('name') \
            .values_list('form_teachers', 'name'):
        forms[staff_id].append(name)
    subjects = defaultdict(set)
    for staff_id, subject in StaffSubjectClass.objects.filter(staff__in=staff).values_list('staff_id', 'subject__name'):
        subjects[staff_id].add(subject)
    rows = []
    for s in staff:
        r = records.get(s.pk)
        rows.append({'staff': s, 'record': r, 'forms': ', '.join(forms[s.pk]),
                     'subjects': ', '.join(sorted(subjects[s.pk]))})
    return rows, {'q': q, 'role': role, 'status': status}


@login_required
def all_staff(request):
    if not can_manage(request.user):
        messages.error(request, 'Only a school administrator can see every staff member\'s details.')
        return redirect('dashboard:router')
    rows, filters = _staff_rows(request)
    fmt = export.wanted(request)
    if fmt:
        def d(value):
            return value.isoformat() if value else ''
        out = []
        for row in rows:
            s, r = row['staff'], row['record']
            out.append([s.full_name, s.user.username, s.get_role_display(), getattr(r, 'job_title', ''),
                        getattr(getattr(r, 'department', None), 'name', ''), getattr(r, 'gender', ''),
                        getattr(r, 'phone', ''), s.user.email, d(getattr(r, 'date_of_birth', None)),
                        d(getattr(r, 'date_joined', None)), getattr(r, 'qualification', ''),
                        getattr(r, 'state_of_origin', ''), getattr(r, 'address', ''),
                        getattr(r, 'emergency_name', ''), getattr(r, 'emergency_phone', ''),
                        row['forms'], row['subjects'], 'Active' if s.user.is_active else 'Inactive'])
        return export.respond(fmt, 'Staff', COLUMNS, out, school=getattr(request.tenant, 'name', ''))
    query = request.GET.copy()
    query.pop('export', None)
    return render(request, 'staff/all_staff.html', {
        'rows': rows, **filters, 'roles': Staff.ROLE_CHOICES, 'query': query.urlencode(),
        'missing': sum(1 for r in rows if not (r['record'] and r['record'].phone)),
    })


@login_required
def my_profile(request):
    user = request.user
    if not (user.is_superuser or getattr(user, 'is_staff_user', False)):
        messages.info(request, 'Your details are kept by the school office, and your password is the one on '
                               'your login slip. Ask the office to correct anything or to reset it.')
        return redirect('dashboard:router')
    me = user.staff_profiles.filter(tenant=request.tenant).first()
    rec = None
    if me:
        from hr import services as hr
        rec = hr.record_for(me)
    if request.method == 'POST':
        if request.POST.get('action') == 'password':
            from .views import set_own_password
            problem = set_own_password(request, request.POST.get('current_password', ''),
                                       request.POST.get('new_password', ''),
                                       request.POST.get('confirm_password', ''))
            if problem:
                messages.error(request, problem)
            else:
                messages.success(request, 'Your password is changed. Use the new one next time you sign in.')
            return redirect('users:my_profile')
        problem = _save_details(request, user, me, rec)
        if problem:
            messages.error(request, problem)
        else:
            messages.success(request, 'Your details are saved.')
        return redirect('users:my_profile')
    return render(request, 'staff/my_profile.html', {
        'me': me, 'rec': rec, 'forms': Class.objects.filter(form_teachers=me).order_by('name') if me else [],
        'genders': ['Male', 'Female'],
    })


def _save_details(request, user, me, rec):
    """Save the profile form. Returns what is wrong, or '' when saved."""
    from django.core.validators import validate_email
    from django.core.exceptions import ValidationError
    post = request.POST
    name = ' '.join((post.get('full_name') or '').split())[:255]
    if not name:
        return 'Your name cannot be empty.'
    email = (post.get('email') or '').strip()
    if email:
        try:
            validate_email(email)
        except ValidationError:
            return 'That email address does not look right.'
    photo = request.FILES.get('photo')
    if photo and me:
        from hr import services as hr
        try:
            hr.check_file(photo)
        except hr.HRError as problem:
            return str(problem)
        if not photo.name.lower().endswith(('.jpg', '.jpeg', '.png', '.webp')):
            return 'The photo must be a JPG, PNG or WEBP image.'
    parts = name.split(' ', 1)
    user.first_name, user.last_name = parts[0][:150], (parts[1] if len(parts) > 1 else '')[:150]
    user.email = email
    user.save(update_fields=['first_name', 'last_name', 'email'])
    if me:
        me.full_name = name
        me.save(update_fields=['full_name'])
        for field, size in OWN_TEXT.items():
            setattr(rec, field, (post.get(field) or '').strip()[:size])
        rec.gender = post.get('gender') if post.get('gender') in ('Male', 'Female') else ''
        rec.date_of_birth = _date(post.get('date_of_birth'))
        if photo:
            rec.photo = photo
        rec.save()
    return ''
