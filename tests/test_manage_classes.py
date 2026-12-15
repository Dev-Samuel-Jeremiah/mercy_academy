"""Creating classes with any name the school uses."""
from tenants.middleware import set_current_tenant
from users.models import Class

from .factories import TenantTestCase, make_admin, make_school


class ManageClassesTests(TenantTestCase):

    def setUp(self):
        super().setUp()
        self.school = make_school('alpha')
        self.admin = make_admin(self.school)
        self.client.force_login(self.admin)

    def _post(self, name):
        return self.client.post('/classes/manage/', {'name': name}, HTTP_HOST=self.host(self.school))

    def _names(self):
        set_current_tenant(self.school)
        return sorted(Class.objects.filter(tenant=self.school).values_list('name', flat=True))

    def test_any_name(self):
        for name in ('JSS 1A', 'Grade 7 Gold', 'Creche'):
            self.assertEqual(self._post(name).status_code, 302)
        self.assertEqual(self._names(), ['Creche', 'Grade 7 Gold', 'JSS 1A'])

    def test_spaces_tidied_and_duplicates_refused(self):
        self._post('  Grade   7  ')
        self._post('grade 7')
        self.assertEqual(self._names(), ['Grade 7'])

    def test_blank_name_refused(self):
        r = self._post('   ')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self._names(), [])

    def test_page_offers_suggestions(self):
        page = self.client.get('/classes/manage/', HTTP_HOST=self.host(self.school)).content.decode()
        self.assertIn('list="class-name-suggestions"', page)
        self.assertIn('<option value="JSS 1">', page)
