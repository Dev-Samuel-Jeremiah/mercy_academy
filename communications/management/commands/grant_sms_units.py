"""
Add SMS units to the school without a payment (only matters when
SMS_METERING=True), e.g. after topping up with your SMS provider:

    python manage.py grant_sms_units 1000 --note "Bank transfer 12 Oct"
"""
from django.core.management.base import BaseCommand, CommandError

from communications.connect import ConnectError, grant_units, wallet
from tenants.middleware import clear_current_tenant, get_school, set_current_tenant


class Command(BaseCommand):
    help = 'Add SMS units to the school.'

    def add_arguments(self, parser):
        parser.add_argument('units', type=int)
        parser.add_argument('--note', default='Free units')

    def handle(self, units, note, **options):
        tenant = get_school()
        if not tenant:
            raise CommandError('The school has not been set up yet. Run "python manage.py setup_school".')
        set_current_tenant(tenant)
        try:
            grant_units(tenant, units, note=note)
            balance = wallet(tenant).balance
        except ConnectError as problem:
            raise CommandError(str(problem))
        finally:
            clear_current_tenant()
        self.stdout.write(self.style.SUCCESS(f'{tenant.name} now has {balance:,} SMS units.'))
