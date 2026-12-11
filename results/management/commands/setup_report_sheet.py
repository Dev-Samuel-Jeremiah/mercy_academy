"""
python manage.py setup_report_sheet <tenant-subdomain> [--force-scheme]

Sets a school up for the "Report Sheet" result layout:
  * result-sheet theme  -> report_sheet
  * assessment scheme   -> CA1 20 / CA2 20 / CA3 20 / Exam 40   (only while no term result exists,
                           unless --force-scheme)
  * grading key         -> A+ 90 ... F 0                         (only if the school has none)
  * behaviour and skill items for the Extra Curricular Records   (only the ones missing)
"""
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from results.models import AssessmentScheme, Grading, ResultSheetSettings, Skill, TermResult
from tenants.models import Tenant

GRADES = [('A+', 90, 'Distinction'), ('A', 80, 'Excellent'), ('A-', 75, 'Excellent'), ('B+', 70, 'V. Good'),
          ('B', 65, 'Good'), ('B-', 60, 'Good'), ('C+', 55, 'Average'), ('C', 50, 'Average'), ('D', 45, 'Fair'),
          ('E', 40, 'Needs Improvement'), ('F', 0, 'Needs Improvement')]
BEHAVIOUR = ['Punctuality', 'Attendance', 'Carrying Out Assignment', 'Participation in Sch. Activities',
             'Neatness', 'Honesty', 'Self-Control', 'Relationship With Others']
SKILLS = ['Fluency', 'Handwriting', 'Games/Sport', 'Gymnastic', 'Drawing and Painting', 'Craft', 'Musical Skill',
          'Handling of Tools/Equipment']


class Command(BaseCommand):
    help = 'Configure a school for the Report Sheet result layout (theme, scheme, grading key, skills).'

    def add_arguments(self, parser):
        parser.add_argument('subdomain')
        parser.add_argument('--force-scheme', action='store_true',
                            help='Change the assessment scheme even if term results already exist.')

    @transaction.atomic
    def handle(self, subdomain, force_scheme=False, **opts):
        tenant = Tenant.objects.filter(subdomain=subdomain).first()
        if not tenant:
            raise CommandError(f'No school with subdomain "{subdomain}".')
        say = self.stdout.write

        rs, _ = ResultSheetSettings.objects.get_or_create(tenant=tenant)
        rs.theme = 'report_sheet'
        rs.save()
        say('Theme: report_sheet')

        if TermResult.objects.filter(tenant=tenant).exists() and not force_scheme:
            say('Assessment scheme left alone: scores are already recorded (use --force-scheme to change it).')
        else:
            scheme = AssessmentScheme.objects.filter(tenant=tenant).first() or AssessmentScheme(tenant=tenant)
            scheme.ca1_label, scheme.ca1_max = 'CA1', 20
            scheme.ca2_label, scheme.ca2_max = 'CA2', 20
            scheme.ca3_label, scheme.ca3_max = 'CA3', 20
            scheme.essay_max = 0
            scheme.exam_label, scheme.exam_max = 'Exam', 40
            scheme.save()
            say('Assessment scheme: CA1 20 / CA2 20 / CA3 20 / Exam 40')

        if Grading.objects.filter(tenant=tenant).exists():
            say('Grading key left alone: the school already has one.')
        else:
            for grade, low, words in GRADES:
                Grading.objects.create(tenant=tenant, grade=grade, min_score=Decimal(low), description=words)
            say(f'Grading key: {len(GRADES)} grades added')

        have = set(Skill.objects.filter(tenant=tenant).values_list('category', 'name'))
        added = 0
        for category, names in (('behaviour', BEHAVIOUR), ('skill', SKILLS)):
            for name in names:
                if (category, name) not in have:
                    Skill.objects.create(tenant=tenant, category=category, name=name)
                    added += 1
        say(f'Behaviour and skill items: {added} added')
