"""
Set up the school this installation runs, and its first administrator.

Interactive (asks for anything not given):
    python manage.py setup_school

Non-interactive:
    python manage.py setup_school --name "Sunshine Academy" --email office@sunshine.edu.ng \
        --admin-username admin --admin-password 'a-long-password' --noinput

Run it once. If the school already exists, it can still add another
administrator: python manage.py setup_school --admin-username bursar2
"""
import getpass

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from tenants.middleware import get_school
from tenants.setup import SetupError, create_admin, create_school, seed_calendar, short_code_for


class Command(BaseCommand):
    help = 'Create the school and its first administrator.'

    def add_arguments(self, parser):
        parser.add_argument('--name', help="The school's name")
        parser.add_argument('--email', help="The school's main email address")
        parser.add_argument('--code', help='Short lowercase code, e.g. sunshine (default: from the name)')
        parser.add_argument('--phone', default='')
        parser.add_argument('--address', default='')
        parser.add_argument('--state', default='')
        parser.add_argument('--school-type', default='secondary',
                            choices=['nursery', 'secondary', 'tertiary', 'vocational'])
        parser.add_argument('--admin-username')
        parser.add_argument('--admin-password')
        parser.add_argument('--admin-name', default='', help="Administrator's full name")
        parser.add_argument('--admin-email', default='')
        parser.add_argument('--noinput', '--no-input', action='store_true', help='Never prompt')

    def _ask(self, value, label, opts, default='', secret=False):
        if value:
            return value
        if opts['noinput']:
            if default:
                return default
            raise CommandError(f'{label} is required (running with --noinput).')
        prompt = f'{label}' + (f' [{default}]' if default else '') + ': '
        while True:
            answer = (getpass.getpass(prompt) if secret else input(prompt)).strip()
            if answer or default:
                return answer or default

    def handle(self, *args, **opts):
        school = get_school()
        try:
            if school is None:
                self.stdout.write(self.style.MIGRATE_HEADING('Set up the school'))
                name = self._ask(opts['name'], 'School name', opts, default=settings.SCHOOL_NAME)
                email = self._ask(opts['email'], 'School email', opts)
                code = self._ask(opts['code'], 'Short code', opts, default=short_code_for(name))
                school = create_school(name, email, code, phone=opts['phone'], address=opts['address'],
                                       state=opts['state'], school_type=opts['school_type'])
                seed_calendar(school)
                self.stdout.write(self.style.SUCCESS(f'School created: {school.name}'))
            else:
                self.stdout.write(f'The school is already set up: {school.name}. Adding an administrator.')

            self.stdout.write(self.style.MIGRATE_HEADING('First administrator'))
            username = self._ask(opts['admin_username'], 'Admin username', opts, default='admin')
            password = opts['admin_password']
            if not password:
                if opts['noinput']:
                    raise CommandError('--admin-password is required with --noinput.')
                while True:
                    password = getpass.getpass('Admin password: ')
                    if len(password) < 8:
                        self.stderr.write('Use at least 8 characters.')
                    elif password != getpass.getpass('Again: '):
                        self.stderr.write('The passwords did not match.')
                    else:
                        break
            full_name = opts['admin_name'] or ('' if opts['noinput'] else input('Admin full name: ').strip())
            user = create_admin(school, username, password, full_name=full_name, email=opts['admin_email'])
        except (SetupError, ValidationError) as problem:
            messages = getattr(problem, 'messages', None) or [str(problem)]
            raise CommandError(' '.join(messages))

        self.stdout.write(self.style.SUCCESS(
            f'Administrator "{user.username}" created. Sign in at {school.portal_url}/staff/login/'))
