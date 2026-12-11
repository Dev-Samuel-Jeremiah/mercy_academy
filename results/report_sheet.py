"""
results/report_sheet.py
───────────────────────
Everything the "Report Sheet" layout (templates/results/_report_sheet.html)
shows beyond the shared report-card context: the session summary across the
three terms, the key to rating, behaviour and skill ticks, club, house,
next-term dates, promotion, and the logo and signature as inline images so
they also print in PDF downloads.
"""
import base64
import mimetypes
from decimal import Decimal

from .models import AssessmentScheme, Skill, SkillAssessment, TermResult

LETTERS = {5: 'A', 4: 'B', 3: 'C', 2: 'D', 1: 'E'}
PASS_MARK = 50          # rows below this print in red
PROMOTION_WORDS = {'PROMOTE': 'Promoted', 'CONDITIONAL': 'Promoted on condition', 'REPEAT': 'To repeat the class',
                   'GRADUATE': 'Graduated'}


def num(value, places=2):
    """92.14, 80 or 1303.33: at most two decimals, no trailing zeros."""
    if value is None or value == '':
        return '-'
    text = f'{float(value):.{places}f}'
    return text.rstrip('0').rstrip('.') if '.' in text else text


def _inline(field):
    """An image field as a data: URI (works in the browser and in wkhtmltopdf); None if missing."""
    try:
        if not field:
            return None
        with field.open('rb') as fh:
            data = fh.read()
        kind = mimetypes.guess_type(field.name)[0] or 'image/png'
        return f'data:{kind};base64,' + base64.b64encode(data).decode()
    except Exception:
        return None


def _grade(score, grading_list):
    score = Decimal(str(score))
    return next((g for g in grading_list if score >= g.min_score), None)


def key_to_rating(grading_list):
    """[{range, grade, remark}] from the school's grading, highest first: 90-100, 80-89.99, …"""
    out, upper = [], None
    for g in grading_list:
        low = num(g.min_score)
        out.append({'range': f'{low}-100' if upper is None else f'{low}-{num(upper - Decimal("0.01"))}',
                    'grade': g.grade, 'remark': g.description})
        upper = g.min_score
    return out


def _term_row(student, term, session, grading_list, published_only):
    qs = TermResult.objects.filter(student=student, term=term, session=session, is_not_offering=False)
    if published_only:
        qs = qs.filter(published=True)
    scores = list(qs.values_list('total_score', flat=True))
    if not scores:
        return None
    from .analysis import whole
    total = whole(sum(scores))
    average = round(sum(scores) / len(scores), 2)
    g = _grade(average, grading_list)
    return {'total': total, 'average': average, 'grade': g.grade if g else '', 'remark': g.description if g else ''}


def session_summary(student, session, grading_list, published_only):
    """One row per term of the session, then the cumulative row (mean of the terms that have results)."""
    rows, done = [], []
    for term in sorted(session.terms.all(), key=lambda t: t.name):
        row = _term_row(student, term, session, grading_list, published_only)
        rows.append({'label': term.get_name_display().replace('1st', 'First').replace('2nd', 'Second')
                     .replace('3rd', 'Third'), 'row': row})
        if row:
            done.append(row)
    final = None
    if done:
        total = sum(r['total'] for r in done) / len(done)
        average = round(sum(r['average'] for r in done) / len(done), 2)
        g = _grade(average, grading_list)
        final = {'total': total, 'average': average, 'grade': g.grade if g else '', 'remark': g.description if g else ''}
    return rows, final


def _next_term_ends(term):
    begins = term.resumption_date_next_term
    if not begins:
        return None
    from academics.models import Term
    nxt = Term.objects.filter(start_date__gte=begins).exclude(pk=term.pk).order_by('start_date').first()
    return nxt.end_date if nxt and nxt.end_date else None


def extras(ctx, published_only=False):
    """Add the report-sheet data to a context built by _result_context_for_student."""
    from .views import _get_grading_list
    student, term, session, results = ctx['student'], ctx['term'], ctx['session'], ctx['results']
    school = student.tenant
    grading_list = _get_grading_list()
    scheme = AssessmentScheme.for_tenant(school)
    columns = [c for c in scheme.columns if c['key'] != 'exam']
    exam = next((c for c in scheme.columns if c['key'] == 'exam'), None)

    rows = []
    for r in results:
        rows.append({'subject': r.subject.name, 'scores': [num(getattr(r, c['field'], 0) or 0, 1) for c in columns],
                     'exam': num(r.exam_score or 0, 1), 'total': r.percent, 'avg': num(getattr(r, 'subject_avg', 0), 0),
                     'grade': r.grade, 'remark': r.remark, 'position': getattr(r, 'subject_position', ''),
                     'fail': r.percent < PASS_MARK})

    count = len(results)
    term_total = sum(r.percent for r in results)
    term_average = round(sum(r.total_score for r in results) / count, 2) if count else 0
    tg = _grade(term_average, grading_list) if count else None

    marks = dict(SkillAssessment.objects.filter(student=student, term=term, session=session)
                 .values_list('skill_id', 'score'))
    skills = list(Skill.objects.filter(tenant=school).order_by('id'))

    def ticks(category):
        return [{'name': s.name, 'letter': LETTERS.get(marks.get(s.id))} for s in skills if s.category == category]

    from curriculum.models import ClubMember, PromotionDecision
    clubs = ', '.join(ClubMember.objects.filter(student=student, club__active=True)
                      .values_list('club__name', flat=True)) or '-'
    decision = PromotionDecision.objects.filter(student=student, session=session).first()
    summary_rows, final = session_summary(student, session, grading_list, published_only)

    sheet = dict(ctx)
    sheet.update({
        'school': school,
        'logo_data': _inline(school.logo),
        'signature_data': _inline(getattr(_signature(school), 'signature', None)),
        'sheet_title': f'{term.get_name_display().replace("1st", "First").replace("2nd", "Second").replace("3rd", "Third")}'
                       f', {session.name} Report Sheet',
        'columns': columns, 'exam_col': exam, 'total_max': scheme.total or 100,
        'rows': rows,
        'term_total': term_total, 'term_out_of': count * 100, 'term_average': num(term_average),
        'term_grade': tg.grade if tg else '', 'subject_count': count,
        'session_rows': [{'label': s['label'], 'row': s['row'] and {**s['row'], 'average': num(s['row']['average'])}}
                         for s in summary_rows],
        'session_final': final and {**final, 'total': num(final['total']), 'average': num(final['average'])},
        'key_to_rating': key_to_rating(grading_list),
        'behaviour': ticks('behaviour'), 'skills_ticks': ticks('skill'), 'letters': ['A', 'B', 'C', 'D', 'E'],
        'club': clubs, 'house': student.house.name if getattr(student, 'house', None) else '-',
        'next_term_begins': term.resumption_date_next_term, 'next_term_ends': _next_term_ends(term),
        'promotion': PROMOTION_WORDS.get(decision.outcome, decision.get_outcome_display()) if decision else '',
    })
    return sheet


def _signature(school):
    from .models import HeadTeacherSignature
    return HeadTeacherSignature.objects.filter(tenant=school).first()
