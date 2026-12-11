# Techmiary School Management System — Setup Guide

Each installation runs one school. There are no subdomains, plans, trials or
school sign-ups: you set the school up once on the server and its staff,
students and parents use the portal at one address.

---

## Step 1 — Install

```bash
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.local .env                # local development settings; edit as needed
python manage.py migrate
python manage.py collectstatic --noinput
```

## Step 2 — Set up the school

```bash
python manage.py setup_school
```

It asks for:

- the school's name (press Enter to accept "City of Mercy Christian Academy") and main email address
- a short code (suggested from the name; used in file names and calendar feeds)
- the first administrator's username, password and full name

It also creates the current academic session and its first term. Run it
again at any time to add another administrator.

Without prompts (e.g. in a deploy script):

```bash
python manage.py setup_school --noinput \
  --name "City of Mercy Christian Academy" --email <school email> --state Plateau \
  --admin-username admin --admin-password 'a-long-password' --admin-name "Ada Obi"
```

`python manage.py createsuperuser` also works once the school exists; the new
account joins the school.

## Step 3 — Run it

```bash
python manage.py runserver
```

Open `http://localhost:8000/staff/login/` and sign in as the administrator.

Then, from the sidebar:

- **School → Settings** — name, logo, motto, result-sheet options
- **School Setup & Help** — branding, campuses, data export and backups, help
- **Server & Security** — deployment self-check, security reports
- Add staff, classes, subjects and students as usual

Optional: `python manage.py seed_help` adds the starter help articles and tours.

---

## Going live

1. In `.env`:
   ```
   DEBUG=False
   SECRET_KEY=<a long random value>
   ALLOWED_HOSTS=portal.yourschool.edu.ng
   SCHOOL_PORTAL_URL=https://portal.yourschool.edu.ng
   EMAIL_FROM_NAME=Your School Name
   DB_ENGINE=postgresql            # plus DB_NAME, DB_USER, DB_PASSWORD, DB_HOST, DB_PORT
   FIELD_ENCRYPTION_KEY=<see README, keep a copy safe>
   SECURITY_CONTACT_EMAIL=ict@yourschool.edu.ng
   ```
2. Point a DNS **A record** for `portal.yourschool.edu.ng` at the server.
3. nginx in front of Gunicorn, with an ordinary certificate for that one name:
   ```nginx
   server {
       listen 443 ssl http2;
       server_name portal.yourschool.edu.ng;
       # sudo certbot --nginx -d portal.yourschool.edu.ng
       client_max_body_size 10M;
       location /static/ { alias /path/to/project/staticfiles/; expires 30d; }
       location /media/  { alias /path/to/project/mediafiles/; }
       location / {
           proxy_pass http://127.0.0.1:8000;
           proxy_set_header Host $host;
           proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
           proxy_set_header X-Forwarded-Proto $scheme;
       }
   }
   server { listen 80; server_name portal.yourschool.edu.ng; return 301 https://$host$request_uri; }
   ```
4. Start Gunicorn:
   ```bash
   gunicorn lms_project.wsgi:application --workers 4 --bind 127.0.0.1:8000
   ```
5. Add the cron jobs listed in the README, including `nightly_backup`.

---

## Moving a school off the old multi-school platform

1. Copy the platform database (or restore a dump of it) to the new server.
2. Set `SCHOOL_CODE=<the school's old subdomain>` in `.env` if the database
   holds more than one school.
3. `python manage.py migrate` — removes plans, subscriptions, coupons, tickets
   and the other platform tables. School records are kept.
4. Sign in with the school's existing admin account.

Rows and accounts of any other school in that database stay invisible, and
those accounts cannot sign in.

---

## Common issues

**"This portal has not been set up yet"** — run `python manage.py setup_school`.

**"Invalid HTTP_HOST header"** — add the host name you are using to
`ALLOWED_HOSTS` in `.env`.

**"CSRF verification failed" on sign-in in production** — `SCHOOL_PORTAL_URL`
must match the address in the browser exactly, including `https://`.

**Links in emails or SMS point to the wrong address** — set
`SCHOOL_PORTAL_URL`.
