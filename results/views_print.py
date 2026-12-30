"""
results/views_print.py
──────────────────────
"Print Results": pick a session, term, class and (optionally) one pupil, then
print the report sheets.

What prints is the very same `results/_report_sheet.html` the portal renders on
screen, so the paper copy matches the live sheet exactly. The template scales
each sheet so it lands on exactly one A4 page.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from academics.models import AcademicSession, Term
from academics.utils import get_active_session, get_active_term
from users.models import ENROLLED_STATUSES, Class, Student

from .report_sheet import _signature, extras
from .views import _get_result_settings, _result_context_for_student


def _url(field):
    """An image field's URL, or None. Used instead of the base64 copy the sheet
    normally carries: this page is printed from the browser, so one crest is
    fetched once for the whole class rather than embedded per pupil. A class of
    forty would otherwise carry forty copies of the same image."""
    try:
        return field.url if field else None
    except Exception:
        return None


def _may_print(user):
    """Admins and staff. Parents and pupils print from their own result page."""
    return bool(
        user.is_superuser
        or getattr(user, 'is_staff_user', False)
        or getattr(user, 'is_staff', False)
    )


@login_required
def print_results(request):
    classes = Class.objects.all().order_by('name')
    terms = Term.objects.all()
    sessions = AcademicSession.objects.all().order_by('-name')

    if not _may_print(request.user):
        messages.error(request, "You do not have permission to print results.")
        return redirect('dashboard:router')

    sel_class = request.GET.get('class', '').strip()
    sel_term = request.GET.get('term', '').strip()
    sel_session = request.GET.get('session', '').strip()
    sel_student = request.GET.get('student', '').strip()
    published_only = request.GET.get('published') == '1'

    session_obj = AcademicSession.objects.filter(id=sel_session).first() if sel_session else None
    session_obj = session_obj or get_active_session()
    term_obj = Term.objects.filter(id=sel_term).first() if sel_term else None
    term_obj = term_obj or get_active_term()
    class_obj = Class.objects.filter(id=sel_class).first() if sel_class else None

    class_students = []
    sheets = []
    skipped = []

    school = request.tenant
    logo_src = _url(getattr(school, 'logo', None))
    sig_src = _url(getattr(_signature(school), 'signature', None))

    if class_obj and session_obj and term_obj:
        class_students = list(
            Student.objects.filter(class_assigned=class_obj, status__in=ENROLLED_STATUSES)
            .order_by('full_name')
        )
        wanted = class_students
        if sel_student:
            wanted = [s for s in class_students if str(s.id) == sel_student]

        for student in wanted:
            ctx = _result_context_for_student(
                student, term_obj, session_obj, published_only=published_only
            )
            if not ctx['results']:
                skipped.append(student)
                continue
            # The sheet is only in the context when the school's theme is the report
            # sheet; build it either way, since this page always prints that design.
            sheet = ctx.get('sheet') or extras(ctx, published_only)
            if logo_src:
                sheet['logo_src'] = logo_src
            if sig_src:
                sheet['signature_src'] = sig_src
            sheets.append({'student': student, 'sheet': sheet})

    return render(request, 'results/print_results.html', {
        'classes': classes,
        'terms': terms,
        'sessions': sessions,
        'selected_class': sel_class,
        'selected_term': str(term_obj.id) if term_obj else sel_term,
        'selected_session': str(session_obj.id) if session_obj else sel_session,
        'selected_student': sel_student,
        'published_only': published_only,
        'class_obj': class_obj,
        'term_obj': term_obj,
        'session_obj': session_obj,
        'class_students': class_students,
        'sheets': sheets,
        'skipped': skipped,
        'filtered': bool(class_obj and session_obj and term_obj),
        'result_settings': _get_result_settings(request.tenant),
    })
