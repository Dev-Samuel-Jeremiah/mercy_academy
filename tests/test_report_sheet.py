"""
The "Report Sheet" result layout (the school's printed report sheet) and the
setup_report_sheet command.
"""
from io import StringIO

from django.core.management import call_command

from results.models import AssessmentScheme, Grading, ResultSheetSettings, Skill, SkillAssessment, TermResult
from tenants.middleware import set_current_tenant

from .test_results_release import Base


class ReportSheetTests(Base):

    def setUp(self):
        super().setUp()
        call_command('setup_report_sheet', self.school.subdomain, stdout=StringIO())
        set_current_tenant(self.school)
        self.cfg.refresh_from_db()
        TermResult.objects.create(tenant=self.school, student=self.ada, class_assigned=self.jss1, subject=self.maths,
                                  session=self.session, term=self.term, ca1_score=18, ca2_score=19, ca3_score=20,
                                  exam_score=35, published=True)
        TermResult.objects.create(tenant=self.school, student=self.ada, class_assigned=self.jss1, subject=self.english,
                                  session=self.session, term=self.term, ca1_score=10, ca2_score=10, ca3_score=10,
                                  exam_score=10, published=True)
        punctual = Skill.objects.get(tenant=self.school, name='Punctuality')
        SkillAssessment.objects.create(tenant=self.school, student=self.ada, skill=punctual, term=self.term,
                                       session=self.session, score=5)

    def test_setup_command(self):
        scheme = AssessmentScheme.for_tenant(self.school)
        self.assertEqual((scheme.ca1_label, scheme.ca1_max, scheme.exam_max), ('CA1', 20, 40))
        self.assertEqual(Grading.objects.filter(tenant=self.school).count(), 11)
        self.assertEqual(Skill.objects.filter(tenant=self.school, category='behaviour').count(), 8)
        self.assertEqual(self.cfg.theme, 'report_sheet')
        # run again: nothing doubles, and recorded scores keep the scheme as it is
        call_command('setup_report_sheet', self.school.subdomain, stdout=StringIO())
        self.assertEqual(Skill.objects.filter(tenant=self.school).count(), 16)
        self.assertEqual(Grading.objects.filter(tenant=self.school).count(), 11)

    def test_report_page_uses_the_sheet(self):
        self.client.force_login(self.admin)
        page = self._get(self._report_url()).content.decode()
        self.assertIn('SUMMARY OF THE SESSION ENDING', page)
        self.assertIn('First Term, 2026/2027 Report Sheet', page)
        self.assertIn('CA1<br>(20)', page)
        self.assertIn('Final Computation(Cumulative)', page)
        self.assertIn('Distinction', page)                 # key to rating
        self.assertIn('class="fail"', page)                # English 40 prints in red
        self.assertIn('&#10003;', page)                    # behaviour tick
        self.assertNotIn('softtenet', page.lower())

    def test_position_when_switched_on(self):
        self.client.force_login(self.admin)
        self.assertNotIn('<b>Position:</b> 1st', self._get(self._report_url()).content.decode())
        self.cfg.show_position = True
        self.cfg.save()
        self.assertIn('<b>Position:</b> 1st', self._get(self._report_url()).content.decode())

    def test_other_themes_keep_the_old_card(self):
        self.cfg.theme = 'classic_gold'
        self.cfg.save()
        self.client.force_login(self.admin)
        page = self._get(self._report_url()).content.decode()
        self.assertNotIn('SUMMARY OF THE SESSION ENDING', page)
        self.assertIn('report-paper', page)
