"""
saas_admin/views_school.py
──────────────────────────
School tools for administrators: branding, data export and sample data,
campuses; and for everyone signed in: the help centre and product tours.
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from users.models import Class, Staff

from . import services as svc
from .models import Article, Branding, Campus, DataExport, Tour, TourSeen


def _admin(user):
    from users.views_profile import can_manage
    return can_manage(user)


def admin_only(view):
    def wrap(request, *a, **kw):
        if not _admin(request.user):
            messages.error(request, 'Only a school administrator can change these settings.')
            return redirect('dashboard:router')
        return view(request, *a, **kw)
    wrap.__name__ = view.__name__
    return login_required(wrap)


# ─────────────────────────────────────────────────────────────────────────────
# F428 branding
# ─────────────────────────────────────────────────────────────────────────────

@admin_only
def branding(request):
    t = request.tenant
    if request.method == 'POST':
        try:
            fav = request.FILES.get('favicon')
            if fav and fav.size > 512 * 1024:
                raise svc.PlatformError('The icon must be smaller than 500 KB.')
            svc.save_branding(t, request.POST, fav)
            messages.success(request, 'Branding saved.')
        except svc.PlatformError as problem:
            messages.error(request, str(problem))
        return redirect('school_tools:branding')
    return render(request, 'saas_admin/school/branding.html', {'b': Branding.objects.filter(tenant=t).first()})


# ─────────────────────────────────────────────────────────────────────────────
# F435 export, F422 sample data, F440 campuses
# ─────────────────────────────────────────────────────────────────────────────

@admin_only
def data(request):
    t = request.tenant
    if request.method == 'POST':
        a = request.POST.get('action')
        try:
            if a == 'export':
                svc.request_export(t, request.user)
                messages.success(request, 'Your export is being prepared — refresh in a minute.')
            elif a == 'sample':
                n = svc.load_sample_data(t)
                messages.success(request, f'Sample school loaded ({n} records). Remove it any time.')
            elif a == 'clear_sample':
                n = svc.clear_sample_data(t)
                messages.success(request, f'Sample data removed ({n} records).')
        except svc.PlatformError as problem:
            messages.error(request, str(problem))
        return redirect('school_tools:data')
    from .models import Backup
    return render(request, 'saas_admin/school/data.html', {
        'exports': DataExport.objects.filter(tenant=t)[:10], 'sandbox': svc.has_sample_data(t),
        'backups': Backup.objects.filter(tenant=t)[:5]})


@admin_only
def export_file(request, pk):
    ex = get_object_or_404(DataExport, pk=pk, tenant=request.tenant, status='READY')
    if not ex.file:
        raise Http404
    return FileResponse(ex.file.open('rb'), as_attachment=True, filename=f'{request.tenant.subdomain}-data.zip')


@admin_only
def campuses(request):
    t = request.tenant
    if request.method == 'POST':
        a = request.POST.get('action')
        if a == 'add' and (request.POST.get('name') or '').strip():
            Campus.objects.get_or_create(tenant=t, name=request.POST['name'].strip()[:120], defaults={
                'code': (request.POST.get('code') or '')[:10], 'address': (request.POST.get('address') or '')[:255],
                'phone': (request.POST.get('phone') or '')[:20]})
        elif a == 'assign':
            c = get_object_or_404(Campus, pk=request.POST.get('campus'), tenant=t)
            for cls in Class.objects.filter(tenant=t, pk__in=request.POST.getlist('classes')):
                svc.assign_class(c, cls)
            c.staff.add(*Staff.objects.filter(tenant=t, pk__in=request.POST.getlist('staff')))
            head = Staff.objects.filter(tenant=t, pk=request.POST.get('head') or 0).first()
            if head:
                c.head = head
                c.save(update_fields=['head'])
        messages.success(request, 'Saved.')
        return redirect('school_tools:campuses')
    return render(request, 'saas_admin/school/campuses.html', {
        'rows': svc.campus_summary(t), 'classes': Class.objects.filter(tenant=t).order_by('name')
        .prefetch_related('campuses'), 'staff': Staff.objects.filter(tenant=t).order_by('full_name')})


@login_required
def pick_campus(request):
    cid = request.POST.get('campus') or ''
    if cid and Campus.objects.filter(tenant=request.tenant, pk=cid).exists():
        request.session['campus_id'] = int(cid)
    else:
        request.session.pop('campus_id', None)
    return redirect(request.POST.get('next') or 'dashboard:router')


# ─────────────────────────────────────────────────────────────────────────────
# F432 help, F433 tours
# ─────────────────────────────────────────────────────────────────────────────

@login_required
def help_home(request):
    q = request.GET.get('q', '')
    arts = svc.search_articles(q)
    cats = {}
    for a in arts:
        cats.setdefault(a.category, []).append(a)
    return render(request, 'saas_admin/help_home.html', {'q': q, 'cats': cats, 'inside': True, 'base': 'dashboard/base.html'})


@login_required
def help_article(request, slug):
    a = get_object_or_404(Article, slug=slug, published=True)
    if request.method == 'POST':
        field = 'helpful_yes' if request.POST.get('helpful') == 'yes' else 'helpful_no'
        Article.objects.filter(pk=a.pk).update(**{field: getattr(a, field) + 1})
        messages.success(request, 'Thanks for the feedback.')
        return redirect('school_tools:help_article', slug=slug)
    Article.objects.filter(pk=a.pk).update(views=a.views + 1)
    return render(request, 'saas_admin/help_article.html', {
        'a': a, 'body': svc.render_body(a.body), 'inside': True, 'base': 'dashboard/base.html',
        'related': Article.objects.filter(published=True, category=a.category).exclude(pk=a.pk)[:5]})


@login_required
@require_POST
def tour_seen(request, pk):
    tour = get_object_or_404(Tour, pk=pk)
    TourSeen.objects.get_or_create(tour=tour, user=request.user)
    return JsonResponse({'ok': True})
