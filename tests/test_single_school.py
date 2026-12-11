"""
One school per installation — and the data-layer scoping that still sits
underneath it.

The portal always serves the one school. Every record still carries a link to
it and the scoped managers still filter on it, so rows from any other school
(e.g. in a database copied from the old multi-school platform) never show up,
and accounts from another school cannot sign in or stay signed in.
"""
import io

from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command
from django.test import override_settings

from results.models import Grading
from tenants.middleware import get_school, set_current_tenant
from tenants.models import Tenant
from users.models import Class, Staff, Student, User

from .factories import TenantTestCase, make_admin, make_class, make_school, make_student


@override_settings(ALLOWED_HOSTS=['*'])
class QueryScopingTests(TenantTestCase):
    """The tenant-scoped managers only return the current school's rows."""

    def setUp(self):
        super().setUp()
        self.a = make_school('alpha')
        self.b = make_school('beta')
        make_student(self.a, 'A/001', full_name='Alpha Child')
        make_student(self.b, 'B/001', full_name='Beta Child')

    def test_students_are_scoped_to_the_current_school(self):
        set_current_tenant(self.a)
        self.assertEqual([s.full_name for s in Student.objects.all()], ['Alpha Child'])
        set_current_tenant(self.b)
        self.assertEqual([s.full_name for s in Student.objects.all()], ['Beta Child'])

    def test_classes_are_scoped_to_the_current_school(self):
        make_class(self.a, 'JSS 1')
        make_class(self.b, 'JSS 1')
        set_current_tenant(self.a)
        self.assertEqual(Class.objects.count(), 1)

    def test_counting_without_a_tenant_sees_everything(self):
        """Management commands run unscoped — that is deliberate, so pin it."""
        set_current_tenant(None)
        self.assertEqual(Student.objects.count(), 2)


@override_settings(ALLOWED_HOSTS=['*'])
class CrossSchoolUrlTests(TenantTestCase):
    """Guessing another school's object id must not reveal anything."""

    def setUp(self):
        super().setUp()
        self.a = make_school('alpha')
        self.b = make_school('beta')
        self.admin_a = make_admin(self.a)
        self.other_student = make_student(self.b, 'B/001', full_name='Beta Child')

    def test_admin_cannot_open_another_schools_student(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(f'/students/edit/{self.other_student.id}/',
                                   HTTP_HOST=self.host(self.a))
        self.assertNotEqual(response.status_code, 200)
        if response.status_code == 200:  # pragma: no cover - guarded above
            self.assertNotContains(response, 'Beta Child')

    def test_admin_student_list_shows_only_their_school(self):
        self.client.force_login(self.admin_a)
        response = self.client.get('/students/all/', HTTP_HOST=self.host(self.a))
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, 'Beta Child')


@override_settings(ALLOWED_HOSTS=['*'])
class LoginIsolationTests(TenantTestCase):
    """Only accounts of the school this portal serves can sign in."""

    def setUp(self):
        super().setUp()
        self.a = make_school('alpha')
        self.b = make_school('beta')

    def test_same_username_can_exist_at_two_schools(self):
        make_admin(self.a, username='john', password='alpha-pass-1')
        make_admin(self.b, username='john', password='beta-pass-1')
        self.assertEqual(User.objects.filter(username='john').count(), 2)

    def test_another_schools_account_cannot_sign_in(self):
        make_admin(self.a, username='john', password='alpha-pass-1')
        make_admin(self.b, username='john', password='beta-pass-1')
        # The other school's password, on this school's portal.
        self.client.post('/staff/login/', {'username': 'john', 'password': 'beta-pass-1'},
                         HTTP_HOST=self.host(self.a))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_another_schools_session_is_signed_out(self):
        intruder = make_admin(self.b, username='betaonly')
        self.client.force_login(intruder)
        response = self.client.get('/dashboard/', HTTP_HOST=self.host(self.a))
        self.assertRedirects(response, '/staff/login/', fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_staff_signs_in_at_their_own_school(self):
        user = make_admin(self.a, username='john', password='alpha-pass-1')
        self.client.post('/staff/login/', {'username': 'john', 'password': 'alpha-pass-1'},
                         HTTP_HOST=self.host(self.a))
        self.assertEqual(self.client.session.get('_auth_user_id'), str(user.pk))

    def test_student_login_is_scoped_by_school(self):
        """Two schools using the same admission number must not reach each other."""
        make_student(self.a, 'STU001', student_password='alpha-pass-1')
        make_student(self.b, 'STU001', student_password='beta-pass-1')
        self.client.post('/student/login/',
                         {'admission_number': 'STU001', 'password': 'beta-pass-1'},
                         HTTP_HOST=self.host(self.a))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_parent_login_is_scoped_by_school(self):
        make_student(self.a, 'STU001', parent_password='alpha-par-1')
        make_student(self.b, 'STU001', parent_password='beta-par-1')
        self.client.post('/parent/login/',
                         {'admission_number': 'STU001', 'password': 'beta-par-1'},
                         HTTP_HOST=self.host(self.a))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_parent_signs_in_at_their_own_school(self):
        make_student(self.a, 'STU001', parent_password='alpha-par-1')
        self.client.post('/parent/login/',
                         {'admission_number': 'STU001', 'password': 'alpha-par-1'},
                         HTTP_HOST=self.host(self.a))
        self.assertIn('_auth_user_id', self.client.session)


@override_settings(ALLOWED_HOSTS=['*'])
class PerSchoolUniquenessTests(TenantTestCase):
    """One school's names must never block another school from using them."""

    def setUp(self):
        super().setUp()
        self.a = make_school('alpha')
        self.b = make_school('beta')

    def test_both_schools_can_use_the_same_grade(self):
        for school in (self.a, self.b):
            set_current_tenant(school)
            Grading.objects.create(tenant=school, grade='A1', min_score=75)
        set_current_tenant(None)  # count across both schools
        self.assertEqual(Grading.objects.filter(grade='A1').count(), 2)

    def test_both_schools_can_use_the_same_hostel_name(self):
        from hostel.models import Hostel
        for school in (self.a, self.b):
            set_current_tenant(school)
            Hostel.objects.create(tenant=school, name='Boys Hostel')
        set_current_tenant(None)
        self.assertEqual(Hostel.objects.filter(name='Boys Hostel').count(), 2)

    def test_both_schools_can_use_the_same_subject(self):
        from users.models import Subject
        for school in (self.a, self.b):
            set_current_tenant(school)
            Subject.objects.create(tenant=school, name='Mathematics')
        set_current_tenant(None)
        self.assertEqual(Subject.objects.filter(name='Mathematics').count(), 2)


@override_settings(ALLOWED_HOSTS=['*'])
class FormChoiceScopingTests(TenantTestCase):
    """Dropdowns must only offer the current school's records."""

    def setUp(self):
        super().setUp()
        self.a = make_school('alpha')
        self.b = make_school('beta')
        make_class(self.a, 'Alpha Class')
        make_class(self.b, 'Beta Class')

    def test_announcement_class_choices_are_scoped(self):
        from announcement.forms import AnnouncementForm
        set_current_tenant(self.a)
        names = [str(c) for c in AnnouncementForm().fields['school_class'].queryset]
        self.assertIn('Alpha Class', names)
        self.assertNotIn('Beta Class', names)

    def test_cbt_exam_class_choices_are_scoped(self):
        from cbt.forms import ExamForm
        set_current_tenant(self.b)
        names = [str(c) for c in ExamForm().fields['classes'].queryset]
        self.assertIn('Beta Class', names)
        self.assertNotIn('Alpha Class', names)


@override_settings(ALLOWED_HOSTS=['*'])
class SingleSchoolTests(TenantTestCase):
    """The portal serves one school, whatever address it is reached on."""

    def test_before_setup_the_portal_says_how_to_set_up(self):
        response = self.client.get('/staff/login/', HTTP_HOST='localhost')
        self.assertContains(response, 'setup_school', status_code=503)

    @override_settings(ALLOWED_HOSTS=['localhost', 'beta.localhost', 'portal.example.ng'])
    def test_serves_the_first_school_for_any_address(self):
        alpha = make_school('alpha')
        make_school('beta')
        for host in ('localhost', 'beta.localhost', 'portal.example.ng'):
            response = self.client.get('/staff/login/', HTTP_HOST=host)
            self.assertEqual(response.status_code, 200, host)
            self.assertEqual(response.wsgi_request.tenant, alpha)

    def test_school_code_setting_picks_the_school(self):
        make_school('alpha')
        beta = make_school('beta')
        with self.settings(SCHOOL_CODE='beta'):
            from django.core.cache import cache
            cache.clear()
            self.assertEqual(get_school(), beta)

    def test_portal_url_comes_from_settings(self):
        school = make_school('alpha')
        with self.settings(SCHOOL_PORTAL_URL='https://portal.alpha.ng'):
            self.assertEqual(school.portal_url, 'https://portal.alpha.ng')

    def test_platform_pages_are_gone(self):
        make_school('alpha')
        for path in ('/console/', '/start/', '/subscription/', '/pricing/', '/register/', '/free/',
                     '/account/', '/support/', '/agent/'):
            self.assertEqual(self.client.get(path, HTTP_HOST='localhost').status_code, 404, path)

    def test_admin_cannot_add_a_second_school(self):
        school = make_school('alpha')
        admin = make_admin(school)
        admin.is_staff = True
        admin.save()
        self.client.force_login(admin)
        self.assertEqual(self.client.get('/admin/tenants/tenant/add/', HTTP_HOST='localhost').status_code, 403)


@override_settings(ALLOWED_HOSTS=['*'])
class SetupSchoolCommandTests(TenantTestCase):

    def _run(self, *args):
        out = io.StringIO()
        call_command('setup_school', *args, '--noinput', stdout=out)
        return out.getvalue()

    def test_sets_up_the_school_and_its_first_admin(self):
        out = self._run('--name', 'Sunshine Academy', '--email', 'office@sunshine.example',
                        '--admin-username', 'head', '--admin-password', 'Sunny-pass-2026', '--admin-name', 'Ada Obi')
        self.assertIn('School created: Sunshine Academy', out)
        school = Tenant.objects.get()
        self.assertEqual(school.subdomain, 'sunshine-academy')
        user = User.objects.get(username='head')
        self.assertEqual(user.tenant, school)
        self.assertTrue(user.is_superuser and user.is_staff and user.is_staff_user)
        self.assertEqual(Staff._base_manager.get(user=user).role, 'ADMIN')
        from academics.models import AcademicSession
        self.assertTrue(AcademicSession._base_manager.filter(tenant=school, is_active=True).exists())
        response = self.client.post('/staff/login/', {'username': 'head', 'password': 'Sunny-pass-2026'},
                                    HTTP_HOST='localhost')
        self.assertEqual(self.client.session.get('_auth_user_id'), str(user.pk))
        self.assertEqual(response.status_code, 302)

    def test_a_second_run_only_adds_an_administrator(self):
        self._run('--name', 'Sunshine Academy', '--email', 'office@sunshine.example',
                  '--admin-username', 'head', '--admin-password', 'Sunny-pass-2026')
        out = self._run('--name', 'Other School', '--email', 'x@other.example',
                        '--admin-username', 'bursar', '--admin-password', 'Bursar-pass-2026')
        self.assertIn('already set up', out)
        self.assertEqual(Tenant.objects.count(), 1)
        self.assertEqual(User.objects.get(username='bursar').tenant, Tenant.objects.get())

    def test_refuses_a_duplicate_username(self):
        self._run('--name', 'Sunshine Academy', '--email', 'office@sunshine.example',
                  '--admin-username', 'head', '--admin-password', 'Sunny-pass-2026')
        with self.assertRaises(CommandError):
            self._run('--admin-username', 'head', '--admin-password', 'Another-pass-1')

    def test_createsuperuser_joins_the_school(self):
        school = make_school('alpha')
        user = get_user_model().objects.create_superuser('root', 'root@example.com', 'Root-pass-2026')
        self.assertEqual(user.tenant, school)
