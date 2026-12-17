"""
lms_project/settings.py — Techmiary school management system (one school per installation)
"""
import sys
from pathlib import Path
from decouple import Config, RepositoryEnv, Csv

BASE_DIR = Path(__file__).resolve().parent.parent
config = Config(RepositoryEnv(BASE_DIR / ".env"))

# ── Django Core ──────────────────────────────────────────────────
SECRET_KEY = config('SECRET_KEY')
DEBUG      = config('DEBUG', default=False, cast=bool)
ALLOWED_HOSTS = config('ALLOWED_HOSTS', cast=Csv())

# ── AI keys ──────────────────────────────────────────────────────
# NOTE: previously loaded twice (once via python-dotenv/os.getenv, once
# via decouple). Both were reading the same .env file, so this is
# consolidated to a single source of truth (decouple).
OPENAI_API_KEY = config('OPENAI_API_KEY', default='')
GEMINI_API_KEY = config('GEMINI_API_KEY', default='')
ANTHROPIC_API_KEY = config('ANTHROPIC_API_KEY', default='')
# Which AI to try first ('openai', 'gemini' or 'claude'); the others are fallbacks
# when they have a key. Schools can override this per feature under AI settings.
AI_DEFAULT_PROVIDER = config('AI_DEFAULT_PROVIDER', default='openai')
OPENAI_MODEL    = config('OPENAI_MODEL', default='gpt-4o-mini')
GEMINI_MODEL    = config('GEMINI_MODEL', default='gemini-2.0-flash')
ANTHROPIC_MODEL = config('ANTHROPIC_MODEL', default='claude-sonnet-4-20250514')
# Default monthly AI allowance per school, in tokens (about 750 words per 1,000 tokens).
AI_MONTHLY_TOKENS = config('AI_MONTHLY_TOKENS', default=300000, cast=int)

# The address people use to reach this school's portal, without a trailing
# slash, e.g. https://portal.myschool.edu.ng  (used in emails, SMS and QR codes)
SCHOOL_PORTAL_URL = config('SCHOOL_PORTAL_URL', default='http://localhost:8000').rstrip('/')
# The school's name: the default offered by `manage.py setup_school`
SCHOOL_NAME = config('SCHOOL_NAME', default='City of Mercy Christian Academy')
# Optional: the short code of the school to serve, if the database holds more
# than one (e.g. a copy taken from the old multi-school platform).
SCHOOL_CODE = config('SCHOOL_CODE', default='')

# The wkhtmltopdf program used for PDF report cards and receipts (found on the PATH,
# e.g. /usr/bin or /usr/local/bin; set WKHTMLTOPDF to override)
import shutil as _shutil
WKHTMLTOPDF = config('WKHTMLTOPDF', default='') or _shutil.which('wkhtmltopdf') or '/usr/bin/wkhtmltopdf'

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'widget_tweaks',
    # The school record every other record belongs to
    'tenants.apps.TenantsConfig',
    'admissions',
    'safety',
    'curriculum',
    # School apps
    'users',
    'academics.apps.AcademicsConfig',
    'cbt',
    'dashboard',
    'results',
    'classroom',
    'inventory',
    'announcement',
    'timetable',
    'finance',
    'payroll',
    'hostel',
    'communications',
    'idcards',
    'assistant',
    'hr',
    'family',
    'studentlife',
    'teaching',
    'transport',
    'library',
    'welfare',
    'facilities',
    'saas_admin',
    'security.apps.SecurityConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'users.audit.CurrentUserMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
    'tenants.middleware.TenantMiddleware',
    'lms_project.middleware.OneSessionPerBrowserMiddleware',
    'security.middleware.LoginThrottleMiddleware',
    'security.middleware.SecurityGateMiddleware',
    'security.middleware.SecurityHeadersMiddleware',
]

ROOT_URLCONF = 'lms_project.urls'
# Branded page when a form's CSRF check fails (e.g. session expired)
CSRF_FAILURE_VIEW = 'lms_project.error_views.csrf_failure'

TEMPLATES = [{
    'BACKEND': 'django.template.backends.django.DjangoTemplates',
    'DIRS': [BASE_DIR / 'templates'],
    'APP_DIRS': True,
    'OPTIONS': {'context_processors': [
        'django.template.context_processors.debug',
        'django.template.context_processors.request',
        'django.contrib.auth.context_processors.auth',
        'django.contrib.messages.context_processors.messages',
        'academics.context_processors.active_academic_context',
        'tenants.context_processors.tenant_context',
        'saas_admin.context_processors.platform',
    ]},
}]

WSGI_APPLICATION = 'lms_project.wsgi.application'

# ── Database ─────────────────────────────────────────────────────
# Switches automatically based on DB_ENGINE in .env.
#   DB_ENGINE=sqlite       -> local dev (default, zero setup)
#   DB_ENGINE=postgresql   -> production
DB_ENGINE = config('DB_ENGINE', default='sqlite')

if DB_ENGINE == 'postgresql':
    DATABASES = {'default': {
        'ENGINE':   'django.db.backends.postgresql',
        'NAME':     config('DB_NAME'),
        'USER':     config('DB_USER'),
        'PASSWORD': config('DB_PASSWORD'),
        'HOST':     config('DB_HOST', default='localhost'),
        'PORT':     config('DB_PORT', default='5432'),
    }}
else:
    DATABASES = {'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }}

# ── Cache ───────────────────────────────────────────────────────────────────
# Set REDIS_URL to share one cache across all Gunicorn workers. Without it we
# fall back to a per-process cache, which is fine for a single worker but means
# each worker caches tenants separately (status changes can take a minute to
# show up on every worker).
# ── Running the test suite ──────────────────────────────────────────────────
# Never let `manage.py test` reach a real email or SMS provider: a developer
# machine with live keys would otherwise message real parents (and bill for it).
TESTING = 'test' in sys.argv
SMS_ENABLED = config('SMS_ENABLED', default=True, cast=bool)
# Secret part of the SMS delivery-report webhook URL: /communications/dlr/<token>/ (empty = webhook off)
SMS_DLR_TOKEN = config('SMS_DLR_TOKEN', default='')
# SMS units (F246). With SMS_METERING on, a school can only send SMS while it has units.
SMS_METERING = config('SMS_METERING', default=False, cast=bool)
SMS_UNIT_PRICE = config('SMS_UNIT_PRICE', default='4.00')        # naira per unit
SMS_FREE_UNITS = config('SMS_FREE_UNITS', default=0, cast=int)   # given to each school once
SMS_LOW_UNITS = config('SMS_LOW_UNITS', default=200, cast=int)   # warn admins below this
SMS_BUNDLES = [500, 1000, 5000, 10000]
# WhatsApp Business Cloud API (F241) — from developers.facebook.com → your app → WhatsApp
WHATSAPP_TOKEN = config('WHATSAPP_TOKEN', default='')
WHATSAPP_PHONE_NUMBER_ID = config('WHATSAPP_PHONE_NUMBER_ID', default='')
WHATSAPP_VERIFY_TOKEN = config('WHATSAPP_VERIFY_TOKEN', default='')   # any text; also typed into Meta's webhook form
WHATSAPP_APP_SECRET = config('WHATSAPP_APP_SECRET', default='')       # checks webhook signatures
# Secret part of the inbound SMS webhook URL: /hooks/sms-inbound/<token>/ (empty = off)
SMS_INBOUND_TOKEN = config('SMS_INBOUND_TOKEN', default='')
if TESTING:
    WHATSAPP_TOKEN = WHATSAPP_PHONE_NUMBER_ID = WHATSAPP_APP_SECRET = ''
    SMS_METERING = False
if TESTING:
    EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'
    SMS_ENABLED = False
    # Tests create hundreds of users; the production hasher is deliberately
    # slow, which made the suite take many minutes. Never used outside tests.
    PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
    # Nor a real AI provider (cost, and flaky tests). Tests that need AI set a
    # fake key and replace the network call.
    OPENAI_API_KEY = GEMINI_API_KEY = ANTHROPIC_API_KEY = ''

# ── Background work ─────────────────────────────────────────────────────────
# Bulk email/SMS runs on a small thread pool so requests return immediately.
# RUN_TASKS_EAGERLY=True runs them inline (used by the test suite).
BACKGROUND_WORKERS  = config('BACKGROUND_WORKERS', default=4, cast=int)
RUN_TASKS_EAGERLY   = config('RUN_TASKS_EAGERLY', default=False, cast=bool)

REDIS_URL = config('REDIS_URL', default='')
if REDIS_URL:
    CACHES = {'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'KEY_PREFIX': 'techmiary',
    }}
else:
    CACHES = {'default': {
        'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
        'LOCATION': 'techmiary-local',
    }}

SESSION_ENGINE = 'django.contrib.sessions.backends.db'
SESSION_COOKIE_AGE = 1209600
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_SAVE_EVERY_REQUEST = True

# Must be False in dev — cookies over plain http on localhost won't be
# sent by the browser if Secure=True
SESSION_COOKIE_SECURE   = False if DEBUG else True
CSRF_COOKIE_SECURE      = False if DEBUG else True
SESSION_COOKIE_SAMESITE = 'Lax'
CSRF_COOKIE_SAMESITE    = 'Lax'
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_SSL_REDIRECT = False if DEBUG else True

# Nginx terminates TLS and proxies to Gunicorn over plain HTTP.
# Without this, Django can't tell the request was HTTPS, and
# SECURE_SSL_REDIRECT=True above will cause an infinite redirect loop.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

if not DEBUG:
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
    X_FRAME_OPTIONS = 'DENY'

# Forms may be posted from the portal address, plus any extra origins listed
# in .env (comma-separated, e.g. https://www.myschool.edu.ng).
CSRF_TRUSTED_ORIGINS = [SCHOOL_PORTAL_URL] + config('CSRF_TRUSTED_ORIGINS', default='', cast=Csv())
if DEBUG:
    CSRF_TRUSTED_ORIGINS += ['http://localhost:8000', 'http://127.0.0.1:8000']

AUTH_USER_MODEL = 'users.User'
LOGIN_URL = '/staff/login/'
LOGIN_REDIRECT_URL = '/dashboard/'
# Usernames are unique within the school (users.User.Meta.constraints);
# TenantUserManager.get_by_natural_key resolves logins.
SILENCED_SYSTEM_CHECKS = ['auth.W004']

AUTHENTICATION_BACKENDS = [
    'users.backends.ParentBackend',
    'django.contrib.auth.backends.ModelBackend',
]
# ── Master passwords (legacy) ────────────────────────────────────────────────
# One shared password that signs in as ANY student / ANY parent. A single leak
# exposes every account in the school, so this is OFF unless a deployment
# explicitly turns it back on. Students and parents each have their own
# password (see users/passwords.py), which is what the login pages use.
ALLOW_MASTER_PASSWORDS  = config('ALLOW_MASTER_PASSWORDS', default=False, cast=bool)
MASTER_STUDENT_PASSWORD = config('MASTER_STUDENT_PASSWORD', default='')
MASTER_PARENT_PASSWORD  = config('MASTER_PARENT_PASSWORD', default='')
# One master password that signs in as any staff member, student or parent.
# Same rule as above: it only works when ALLOW_MASTER_PASSWORDS=True, and every
# use is logged. Set it only in the server's private .env — never in the code.
MASTER_PASSWORD         = config('MASTER_PASSWORD', default='')

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
    {'NAME': 'security.validators.SchoolPasswordPolicy'},   # each school's own rules (F447)
]

# ── Security, privacy & compliance (security app) ───────────────────────────
# Encrypts medical, counselling, safeguarding and support notes (F453). Set it and keep a copy safe.
FIELD_ENCRYPTION_KEY = config('FIELD_ENCRYPTION_KEY', default='')
# Signed links for personal files (F459)
SIGNED_MEDIA_HOURS = config('SIGNED_MEDIA_HOURS', default=6, cast=int)
SIGNED_MEDIA_ACCEL = config('SIGNED_MEDIA_ACCEL', default='')     # e.g. /protected-media/ with nginx
# Content-Security-Policy (F457). CSP_REPORT_ONLY=True to try it without blocking anything.
CSP_ENABLED = config('CSP_ENABLED', default=True, cast=bool)
CSP_REPORT_ONLY = config('CSP_REPORT_ONLY', default=False, cast=bool)
CSP_EXTRA = {}            # e.g. {'script-src': ['https://example.com']}
SECURITY_CONTACT_EMAIL = config('SECURITY_CONTACT_EMAIL', default='')

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Lagos'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'mediafiles'
# Files that must never be reachable by URL — student documents such as birth
# certificates and medical reports. Served only through permission-checked views.
PRIVATE_MEDIA_ROOT = Path(config('PRIVATE_MEDIA_ROOT', default=str(BASE_DIR / 'private_media')))
MAX_UPLOAD_SIZE = 5242880
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

EMAIL_BACKEND = 'django.core.mail.backends.smtp.EmailBackend'
EMAIL_HOST = 'smtp.gmail.com'
EMAIL_PORT = 587
EMAIL_USE_TLS = True
EMAIL_HOST_USER = config('EMAIL_HOST_USER')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD')
# Name shown as the sender of the portal's emails, e.g. "Sunshine Academy"
EMAIL_FROM_NAME = config('EMAIL_FROM_NAME', default=SCHOOL_NAME)
DEFAULT_FROM_EMAIL = f"{EMAIL_FROM_NAME} <{config('EMAIL_HOST_USER')}>"
# FIX: without a timeout, a blocked/slow SMTP connection (common on VPS
# providers that throttle outbound port 587) makes send_mail() hang for the
# entire request — the gunicorn worker eventually times out and the browser
# sees nothing happen. This bounds it to 10s.
EMAIL_TIMEOUT = config('EMAIL_TIMEOUT', default=10, cast=int)


# Where Django emails you when a 500 error happens in production
# (requires DEBUG=False and a working EMAIL_* config above).
ADMINS = [('Jeremiah', config('ADMIN_EMAIL', default=config('EMAIL_HOST_USER')))]
SERVER_EMAIL = DEFAULT_FROM_EMAIL

TERMII_API_KEY   = config('TERMII_API_KEY')
TERMII_SENDER_ID = config('TERMII_SENDER_ID', default='TITMIARY')
AT_API_KEY       = config('AT_API_KEY',  default='')
AT_USERNAME      = config('AT_USERNAME', default='sandbox')
AT_SENDER_ID     = config('AT_SENDER_ID', default=None)

SCHOOL_PHONE      = config('SCHOOL_PHONE', default='')

# ── Logging ──────────────────────────────────────────────────────
# Errors go to console (captured by systemd/journalctl in production)
# instead of silently disappearing when DEBUG=False.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {'class': 'logging.StreamHandler'},
    },
    'root': {
        'handlers': ['console'],
        'level': 'INFO',
    },
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}
if TESTING:
    # Uploaded and generated files from tests go to a throwaway folder,
    # never into the real media directories.
    import tempfile as _tempfile
    MEDIA_ROOT = Path(_tempfile.mkdtemp(prefix='techmiary-test-media-'))
    PRIVATE_MEDIA_ROOT = Path(_tempfile.mkdtemp(prefix='techmiary-test-private-'))
