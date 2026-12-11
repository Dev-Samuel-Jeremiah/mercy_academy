"""
security/views_console.py
─────────────────────────
Server & security page for school administrators: deployment self-check
(F455), security reports from the public and penetration tests (F460), and
the full audit trail (F444).
"""
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from saas_admin.services import date_or

from . import services as svc
from .models import PenTest, VulnerabilityReport


def platform_only(view):
    """School administrators only (they run the server for this school)."""
    def wrap(request, *a, **kw):
        if not svc.is_admin(request.user, request.tenant):
            messages.error(request, 'Only a school administrator can open this page.')
            return redirect('dashboard:router')
        return view(request, *a, **kw)
    wrap.__name__ = view.__name__
    return login_required(wrap)


@platform_only
def home(request):
    if request.method == 'POST':
        op = request.POST.get('op')
        if op == 'report':
            v = get_object_or_404(VulnerabilityReport, pk=request.POST.get('id'))
            if request.POST.get('status') in dict(VulnerabilityReport.STATUSES):
                v.status = request.POST['status']
            v.notes = (request.POST.get('notes') or '').strip()
            try:
                v.reward = max(Decimal(str(request.POST.get('reward') or 0)), Decimal('0'))
            except InvalidOperation:
                pass
            if v.status in ('FIXED', 'REJECTED', 'DUPLICATE') and not v.resolved_at:
                v.resolved_at = timezone.now()
            v.save()
            svc.log_event('SETTINGS', f'Security report {v.reference} → {v.get_status_display()}', request=request,
                          tenant=request.tenant)
            messages.success(request, f'{v.reference} saved.')
        elif op == 'pentest':
            p = PenTest.objects.filter(pk=request.POST.get('id') or 0).first() or PenTest()
            p.title = (request.POST.get('title') or '').strip()[:160] or 'Penetration test'
            p.vendor = (request.POST.get('vendor') or '')[:160]
            p.scope = request.POST.get('scope') or ''
            p.starts = date_or(request.POST.get('starts'), timezone.localdate())
            p.ends = date_or(request.POST.get('ends'))
            p.next_due = date_or(request.POST.get('next_due'))
            if request.POST.get('status') in dict(PenTest.STATUSES):
                p.status = request.POST['status']
            for f in ('high', 'medium', 'low', 'fixed'):
                try:
                    setattr(p, f, max(int(request.POST.get(f) or 0), 0))
                except ValueError:
                    pass
            p.notes = request.POST.get('notes') or ''
            if request.FILES.get('report'):
                if not request.FILES['report'].name.lower().endswith('.pdf'):
                    messages.error(request, 'Upload the report as a PDF.')
                    return redirect('console_security:home')
                p.report = request.FILES['report']
            p.save()
            messages.success(request, 'Penetration test saved.')
        return redirect('console_security:home')
    return render(request, 'security/console/home.html', {
        'checks': svc.security_check(), 'reports': VulnerabilityReport.objects.all()[:100],
        'tests': PenTest.objects.all(), 'statuses': VulnerabilityReport.STATUSES, 'pt_statuses': PenTest.STATUSES,
        'edit': PenTest.objects.filter(pk=request.GET.get('pentest') or 0).first()})


@platform_only
def report_file(request, pk):
    p = get_object_or_404(PenTest, pk=pk)
    if not p.report:
        raise Http404
    return FileResponse(p.report.open('rb'), as_attachment=True, filename=f'pentest-{p.starts}.pdf')
