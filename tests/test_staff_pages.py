"""
"All staff" (administrators see every staff member and download them as
Excel) and "My profile" (staff fill in their own details and change their
own password).
"""
import io
import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings

from tenants.middleware import set_current_tenant
from users.models import Staff, User

from .factories import TenantTestCase, make_admin, make_class, make_school, make_student, make_teacher


def _png(name='me.png'):
    from PIL import Image
    buf = io.BytesIO()
    Image.new('RGB', (300, 400), (120, 90, 60)).save(buf, 'PNG')
    return SimpleUploadedFile(name, buf.getvalue(), content_type='image/png')


@override_settings(ALLOWED_HOSTS=['*'])
class StaffPagesBase(TenantTestCase):

    def setUp(self):
        super().setUp()
        media = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, media, ignore_errors=True)
        override = override_settings(MEDIA_ROOT=media)
        override.enable()
        self.addCleanup(override.disable)
        self.school = make_school('alpha')
        self.admin = make_admin(self.school)
        self.teacher = make_teacher(self.school, username='mary', full_name='Mary Daniel')
        set_current_tenant(self.school)
        self.mary = Staff.objects.get(user=self.teacher)
        cls = make_class(self.school, 'Grade 1')
        cls.form_teacher = self.mary
        cls.save()

    def get(self, path):
        return self.client.get(path, HTTP_HOST=self.host(self.school))

    def post(self, path, data):
        return self.client.post(path, data, HTTP_HOST=self.host(self.school))


class AllStaffTests(StaffPagesBase):

    def test_an_admin_sees_every_staff_member(self):
        other = make_school('beta')
        make_teacher(other, username='betateacher', full_name='Someone Else')
        set_current_tenant(self.school)
        self.client.force_login(self.admin)
        page = self.get('/staff/all/')
        self.assertEqual(page.status_code, 200)
        self.assertEqual([r['staff'].full_name for r in page.context['rows']], ['Mary Daniel'])
        self.assertEqual(page.context['rows'][0]['forms'], 'Grade 1')

    def test_the_excel_download_has_a_row_per_staff_member(self):
        from openpyxl import load_workbook
        self.client.force_login(self.admin)
        response = self.get('/staff/all/?export=xlsx')
        self.assertEqual(response['Content-Type'],
                         'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        rows = list(load_workbook(io.BytesIO(response.content)).active.values)
        self.assertEqual(rows[0][0], 'Name')
        self.assertEqual(rows[1][:3], ('Mary Daniel', 'mary', 'Teacher'))
        self.assertIn('Grade 1', rows[1])

    def test_filters(self):
        self.client.force_login(self.admin)
        self.assertEqual(len(self.get('/staff/all/?role=ADMIN').context['rows']), 0)
        self.assertEqual(len(self.get('/staff/all/?q=mary').context['rows']), 1)
        self.teacher.is_active = False
        self.teacher.save()
        self.assertEqual(len(self.get('/staff/all/').context['rows']), 0)
        self.assertEqual(len(self.get('/staff/all/?status=inactive').context['rows']), 1)

    def test_a_teacher_cannot_see_it(self):
        self.client.force_login(self.teacher)
        self.assertEqual(self.get('/staff/all/').status_code, 302)
        self.assertEqual(self.get('/staff/all/?export=xlsx').status_code, 302)


class MyProfileTests(StaffPagesBase):

    def test_a_teacher_fills_in_their_details_and_photo(self):
        self.client.force_login(self.teacher)
        self.assertEqual(self.get('/profile/').status_code, 200)
        self.post('/profile/', {'action': 'details', 'full_name': '  Mary  Ene Daniel ', 'email': 'mary@example.com',
                                'phone': '08031234567', 'gender': 'Female', 'date_of_birth': '1990-05-04',
                                'qualification': 'B.Ed English', 'state_of_origin': 'Plateau',
                                'address': 'Rukuba Road, Jos', 'emergency_name': 'John Daniel',
                                'emergency_phone': '08030000000', 'photo': _png()})
        self.mary.refresh_from_db()
        self.teacher.refresh_from_db()
        rec = self.mary.record
        self.assertEqual(self.mary.full_name, 'Mary Ene Daniel')
        self.assertEqual((self.teacher.first_name, self.teacher.last_name, self.teacher.email),
                         ('Mary', 'Ene Daniel', 'mary@example.com'))
        self.assertEqual((rec.phone, rec.gender, str(rec.date_of_birth), rec.qualification, rec.state_of_origin),
                         ('08031234567', 'Female', '1990-05-04', 'B.Ed English', 'Plateau'))
        self.assertTrue(rec.photo)
        self.assertEqual(self.get(f'/hr/photo/{self.mary.pk}/').status_code, 200)

    def test_bad_details_are_refused(self):
        self.client.force_login(self.teacher)
        self.post('/profile/', {'action': 'details', 'full_name': 'Mary Daniel', 'email': 'not-an-email'})
        self.teacher.refresh_from_db()
        self.assertEqual(self.teacher.email, '')
        self.post('/profile/', {'action': 'details', 'full_name': 'Mary Daniel',
                                'photo': SimpleUploadedFile('me.png', b'not an image')})
        self.mary.refresh_from_db()
        self.assertFalse(getattr(getattr(self.mary, 'record', None), 'photo', None))

    def test_staff_cannot_change_what_the_school_sets(self):
        self.client.force_login(self.teacher)
        self.post('/profile/', {'action': 'details', 'full_name': 'Mary Daniel', 'job_title': 'Principal'})
        self.mary.refresh_from_db()
        self.assertEqual(self.mary.record.job_title, '')
        self.assertEqual(self.mary.role, 'TEACHER')

    def test_changing_my_password(self):
        self.client.force_login(self.teacher)
        self.post('/profile/', {'action': 'password', 'current_password': 'wrong',
                                'new_password': 'Fresh-Pass-2026', 'confirm_password': 'Fresh-Pass-2026'})
        self.teacher.refresh_from_db()
        self.assertTrue(self.teacher.check_password('teach-pass-1'))
        self.post('/profile/', {'action': 'password', 'current_password': 'teach-pass-1',
                                'new_password': 'Fresh-Pass-2026', 'confirm_password': 'Fresh-Pass-2026'})
        self.teacher.refresh_from_db()
        self.assertTrue(self.teacher.check_password('Fresh-Pass-2026'))
        self.assertEqual(self.get('/profile/').status_code, 200)        # still signed in

    def test_an_admin_without_a_staff_record_can_still_use_it(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.get('/profile/').status_code, 200)
        self.post('/profile/', {'action': 'details', 'full_name': 'Veronica Head', 'email': 'head@example.com'})
        self.admin.refresh_from_db()
        self.assertEqual((self.admin.get_full_name(), self.admin.email), ('Veronica Head', 'head@example.com'))

    def test_students_are_sent_back(self):
        student = make_student(self.school, 'STU001', full_name='Ada Bello')
        self.client.force_login(student.user)
        self.assertEqual(self.get('/profile/').status_code, 302)
        self.assertFalse(User.objects.filter(pk=student.user.pk, first_name='Changed').exists())
