"""
A fresh backup of the school's data (the last 14 nightly backups are kept).
Run once a night from cron, e.g. at 01:30:

    python manage.py nightly_backup
"""
from django.core.management.base import BaseCommand

from saas_admin.services import nightly


class Command(BaseCommand):
    help = "Back up the school's data."

    def handle(self, *args, **options):
        out = nightly()
        self.stdout.write(self.style.SUCCESS(f"{out['backups']} backup(s) made."))
