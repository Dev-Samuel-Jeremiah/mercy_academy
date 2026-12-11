# Techmiary School Management System

A school management system built with **Django 5.2**. Each installation runs
**one school**, on its own server and database, at the address you choose
(e.g. `https://portal.yourschool.edu.ng`).

Built and maintained by **Techmiary**.

---

## Quick start

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.local .env            # then edit it — see "Environment" below
python manage.py migrate
python manage.py setup_school # the school's name and email, and the first admin login
python manage.py runserver
```

Open `http://localhost:8000/staff/login/` and sign in with the admin you just
created. Until `setup_school` has been run, every page says how to set up.

Run the tests before pushing:

```bash
python manage.py test tests
```

## How the school record works

| Piece | What it does |
|---|---|
| `tenants.Tenant` | The one school: name, short code, logo, motto, contact details |
| `TenantMiddleware` | Loads the school for every request as `request.tenant`; signs out any account from another school |
| `TenantManager` | Scopes queries to the school |
| `TenantScopedFormMixin` | Scopes dropdowns to the school |

The names are historical (the system used to serve many schools from one
server). Every record still links to the school, which keeps old data and the
code unchanged. When you add a model, keep using `TenantModelMixin`.

If the database holds more than one school (for example a copy taken from the
old multi-school platform), the portal serves the first one created, or the one
whose short code is set in `SCHOOL_CODE`. Rows and accounts of any other school
stay invisible.

`tests/test_single_school.py` covers this.

## Modules

- **Users** — staff, student and parent accounts; usernames are unique per school
- **Academics** — sessions, terms, classes, subjects, promotion
- **Results** — score entry, term and cumulative results, report sheets
- **CBT** — computer-based exams, question bank, bulk upload
- **Classroom** — courses, lessons, assignments, quizzes
- **Timetable** — timetable builder with clash detection, drag-and-drop edits, version history, room booking, free period finder, parent–teacher meeting slots, calendar feeds (iCal) and a corridor bell display
- **Finance** — family wallet, fee structures, Paystack, receipts, invoices
- **Payroll** — salary grades; monthly, bonus and 13th-month runs with PAYE (Nigeria Tax Act 2025), pension, NHF, loans and unpaid leave; bursar → principal → release approvals; bank file, remittance schedules, emailed payslips and a staff self-service page; extra-lesson and cover pay
- **Communications extras** — approval of messages from junior staff, surveys and polls, consent forms signed on the parent portal, birthday greetings, emergency broadcast, delivery reports (set `SMS_DLR_TOKEN` and point your SMS provider's delivery webhook at `/communications/dlr/<token>/`), a messages calendar and a reception TV notice board
- **Communications part 2** — parent–teacher chat with office hours, family message preferences, templates in Nigerian languages, announcement read receipts, optional SMS units to cap spending (off unless `SMS_METERING=True`; `SMS_UNIT_PRICE`, `SMS_FREE_UNITS`; `python manage.py grant_sms_units <units>`), WhatsApp first with SMS fallback (`WHATSAPP_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_VERIFY_TOKEN`, `WHATSAPP_APP_SECRET`; webhook `https://<domain>/hooks/whatsapp/`), and a replies inbox (`SMS_INBOUND_TOKEN`; webhook `https://<domain>/hooks/sms-inbound/<token>/`)
- **Parent experience** (`/family/`) — family hub with a daily digest, fee statement PDF, appointment booking, PTA (levies, meetings, minutes), volunteering, feedback and complaints, the children's teachers, password-free parent sign-in (`/family/login/`) and a termly satisfaction score (NPS)
- **Student experience** (`/life/`) — "My school life" hub: opt-in leaderboards, e-portfolio, career guidance with a JAMB subject combination checker, digital handbook, anonymous bullying reports, wellbeing check-ins with alerts, peer tutoring, goals and shared notes; student surveys
- **Teaching tools** (`/teaching/`) — marking queue, form-class dashboard, weighted gradebook that fills the report-card CA columns, behaviour points, comment bank for report remarks, resource library, name picker and timer, task list, duty roster and handover notes
- **Boarding life** (in Hostel) — bed map, roll call/prep/lights-out with alerts, exeats requested and approved by parents with gate sign-out, visiting-day booking, room inspections, sick bay, diets and menu, housemaster reports, room change requests, night emergency sheet; parents' Boarding page at `/hostel/family/`
- **Transport** — routes, stops and riders with seat limits; termly or monthly transport bills paid from the family wallet; a phone-friendly crew trip page to scan children on and off (ID-card QR or admission number) with parent alerts, delay texts and an end-of-trip "still on the bus" alarm; bus position shared from the crew phone and shown to parents on a map; drivers and licences, vehicle papers with expiry reminders, servicing and fuel with running costs, suggested stop order, field-trip bookings with clash checks, pickup-change requests, incidents, reports and printable manifests; parents' Bus page at `/transport/family/`
- **Library** — catalogue with ISBN lookup (Open Library, no key), copies with barcodes, shelves and branches; a desk for lending and returns by scanning ID cards and book barcodes; renewals, loan limits, reservations with holds; reminders, late fines, lost/damaged charges paid from the family wallet; termly textbook rental; e-books and a WAEC/NECO/BECE/JAMB past-questions archive; reading logs, challenges and badges; recommendations; stock-taking; book requests; donations with thank-you letters; visits; printable Code 128 labels; clearance for leavers (withdrawal is stopped while books or charges are outstanding); reports. Students: `/library/me/` and `/library/search/`; parents: `/library/family/`
- **Health, welfare & discipline** — school-wide sick bay, medical profiles (parents keep them up to date), vaccinations with reminders, medication log with consent, termly health screening, accident reports, emergency contacts by child or class, school health plans/HMO cover; discipline incidents, merit/demerit thresholds (checked automatically when teachers give points), detentions, suspension approval with letters and return meetings, restorative conversations; counselling notes visible only to named counsellors, safeguarding concerns with a chronology for leads, support plans with reviews, sports teams and fitness tests, a wellbeing resource hub and a one-click anonymous wellbeing survey. Roles (nurses, counsellors, safeguarding leads, discipline team) are set at `/welfare/settings/`. Students: `/welfare/me/`; parents: `/welfare/family/`
- **Procurement & facilities** (beside the existing inventory) — requisitions with approval limits, purchase orders emailed to vendors, goods received into the stock ledger, vendors with contracts and ratings; a tagged asset register with depreciation, printable QR tags (scan to see history or report a fault), ICT specs and approved disposals; stock counts with variance; low-stock alerts by WhatsApp/SMS; maintenance requests and a servicing schedule that opens jobs automatically; generator and diesel log; utility bills with monthly running costs; spaces and capacities; cleaning checklists; QR security patrols; lab chemicals with hazards and expiry; kitchen stock and meal costs; hall hire with invoices. Roles and the approval limit are set at `/facilities/settings/`
- **School setup** (admins, under *School Setup & Help*) — School settings (name, logo, motto, result sheets), Branding (colours, icon, sign-in message), Campuses, Data, Export & Backups (CSV ZIP of everything, nightly backups, sample data), a help centre at `/help/` and product tours. Run `python manage.py seed_help` once for the starter help articles and tours; edit them in `/admin/`
- **Security, privacy & compliance** (`/security/`) — lockout after failed sign-ins on every login page, new-device alerts, sessions you can sign out remotely, per-school password rules, a roles & permissions editor, one audit trail across modules (CSV export), NDPA purposes and parental consent (parents choose on the portal), a public privacy notice at `/privacy/` with the DPO and a request form, data subject requests with exports and anonymising, a breach register with the 72-hour NDPC deadline, retention rules, a yearly compliance report, encrypted medical/counselling/safeguarding notes, signed expiring links for personal files, security headers (CSP), and a public disclosure page (`/security/disclosure/`, `/.well-known/security.txt`) with, for school admins, report triage, a penetration-test log and a deployment self-check at `/security/server/`
- **HR** — staff directory, HR files with onboarding checklist, contracts and expiry reminders, appraisals (self-review + head of department), training log, queries and warnings with staff replies, exits with final settlement, and recruitment with a public careers page (`/hr/careers/`)
- **Hostel** — buildings, beds, boarders, exeats, visitors, incidents, meals
- **ID cards** — printable QR ID cards, gate attendance, staff clock-in
- **After-school lessons** — coaching groups with their own weekly time, room and fee, billed apart from school fees
- **Communications** — email/SMS campaigns, fee reminders, result notifications
- **Inventory** — assets, stock movements, maintenance
- **Announcements** — school-wide or class-specific notices, with checked AI translations for parents
- **AI assistants** — lesson-note and question drafts, parent messages that a person approves before sending, report comments; per-school provider choice, fallback and monthly allowance

## Environment

```
SECRET_KEY, DEBUG
ALLOWED_HOSTS              # the portal's host name(s), e.g. portal.yourschool.edu.ng
SCHOOL_PORTAL_URL          # full address, e.g. https://portal.yourschool.edu.ng (used in emails, SMS, QR codes)
CSRF_TRUSTED_ORIGINS       # optional extra origins, comma-separated
SCHOOL_NAME                # City of Mercy Christian Academy (default offered by setup_school)
EMAIL_FROM_NAME            # sender name on emails (defaults to SCHOOL_NAME)
SCHOOL_CODE                # optional; only if the database holds more than one school
DB_ENGINE=postgresql, DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT   # SQLite if DB_ENGINE is unset
EMAIL_HOST_USER, EMAIL_HOST_PASSWORD
TERMII_API_KEY, TERMII_SENDER_ID, AT_API_KEY, AT_USERNAME
PAYSTACK_SECRET_KEY, PAYSTACK_PUBLIC_KEY
OPENAI_API_KEY             # AI assistants; GEMINI_API_KEY / ANTHROPIC_API_KEY are optional fallbacks
AI_DEFAULT_PROVIDER        # openai (default), gemini or claude
OPENAI_MODEL               # default gpt-4o-mini; GEMINI_MODEL, ANTHROPIC_MODEL likewise
AI_MONTHLY_TOKENS          # default allowance per school per month (300000); schools can change theirs
REDIS_URL                  # optional; shares one cache across Gunicorn workers
BACKGROUND_WORKERS         # threads for bulk email/SMS (default 4)
ALLOW_MASTER_PASSWORDS     # default False — see Security
```

Never commit `.env`. If an env file is ever shared (zip, chat, screenshot),
**rotate every key in it**: Paystack, email, Termii, Africa's Talking and any AI keys.

## Security

- **One school.** Only the school's own accounts can sign in; an account from
  any other school in the database is refused and signed out.
- **No shared master passwords.** `ALLOW_MASTER_PASSWORDS` is off by default: one
  shared password that opens every student or parent account is a single point of
  failure. Students and parents each have their own password, visible to admins on
  **All Students**.
- **Django admin is superuser-only.** The admin made by `setup_school` can open it.
- **Error pages** never leak internals; server errors show a reference code that
  matches the server log.

## Roles

| Role | Access |
|---|---|
| School admin | Every module, School Setup, Server & Security, Django admin |
| Teacher | Their classes, results, CBT, courses |
| Bursar / account | Finance, payroll, communications |
| Parent | Their children: results, wallet, announcements |
| Student | Exams, results, courses, ID card |

## Background work

Bulk email and SMS run on a thread pool (`lms_project/tasks.py`) so a bursar
sending hundreds of reminders gets an immediate response; delivery results appear
under **Message Logs**. Set `RUN_TASKS_EAGERLY=True` to run them inline.

## Scheduled jobs (cron)

Every five minutes:

```bash
python manage.py send_scheduled_messages # campaigns whose scheduled time has come
```

Daily:

```bash
python manage.py send_event_reminders    # school event reminders
python manage.py hr_reminders            # staff contracts ending within 30 days
python manage.py send_birthday_greetings # birthday SMS/email (if switched on)
python manage.py send_daily_digests      # family digests, school days ~16:30 (if switched on)
python manage.py duty_reminders          # tomorrow's duties, ~17:00
python manage.py transport_reminders     # expiring vehicle papers and licences, ~07:00
python manage.py library_reminders       # due-soon and overdue notices, released holds, ~07:30
python manage.py welfare_reminders       # vaccinations due, support plan reviews, restorative follow-ups, ~07:15
python manage.py facilities_reminders    # servicing jobs, low-stock alerts, contracts and bills due, ~06:45
python manage.py nightly_backup          # a full backup of the school's records (last 14 kept), ~01:30
python manage.py security_nightly        # retention rules, breach and data-request reminders, ~02:00
```

### Security settings and one-off steps

Add to `.env` (never commit it):

```
FIELD_ENCRYPTION_KEY=...      # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
                              # keep a copy safe: without it encrypted notes cannot be read
SECURITY_CONTACT_EMAIL=security@your-domain   # shown in /.well-known/security.txt; gets security reports
# optional: CSP_REPORT_ONLY=True (try the CSP first), SIGNED_MEDIA_HOURS=6,
#           SIGNED_MEDIA_ACCEL=/protected-media/
```

After deploying this version, once:

```bash
pip install -r requirements.txt             # adds cryptography
python manage.py migrate
python manage.py encrypt_fields              # encrypts existing medical/counselling/safeguarding notes
python manage.py move_signed_media           # moves passports, proofs, lesson files… out of the public folder
python manage.py security_check              # deployment self-check
```

To let nginx send signed files instead of Django:

```
location /protected-media/ { internal; alias /path/to/private_media/signed/; }
```

and set `SIGNED_MEDIA_ACCEL=/protected-media/`.

### HTTPS

Put the portal behind nginx or Caddy with a certificate for its one host name
(e.g. `sudo certbot --nginx -d portal.yourschool.edu.ng`), proxying to
Gunicorn on `127.0.0.1:8000` with `X-Forwarded-Proto` set.

## Deployment

```bash
git pull
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
# restart gunicorn
```

Set `DEBUG=False` in production — the branded error pages only appear when it is off.

Scheduled campaigns (cron):

```bash
* * * * * cd /path/to/project && python manage.py send_scheduled_campaigns >> /var/log/techmiary_campaigns.log 2>&1
```

## Credits

Built by **Techmiary**, Nigeria.
