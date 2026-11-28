# Step 7b: security settings, before the web pages

**Asked:** secure `Backend/config/settings.py` before the pages are built: Django's standard middlewares
(Security, Session, Common, Csrf, Authentication, Messages, XFrameOptions); `SECRET_KEY`, `DEBUG` and
`ALLOWED_HOSTS` read from the `.env` with DEBUG false by default; no start without `SECRET_KEY` when DEBUG is
false; with DEBUG false, secure cookies, HTTPS redirect and HSTS; update `.env.example`; no warning from
`manage.py check --deploy` with production variables; tests and CI keep working.

**Implemented**
- `MIDDLEWARE` with the 7 middlewares in Django's order; `django.contrib.messages` added to `INSTALLED_APPS`
  (needed by its middleware; no table, no migration).
- `DEBUG` is true only for `1`, `true`, `yes` or `on` (any case); missing or anything else is false.
- `SECRET_KEY`: missing or blank with DEBUG false raises `ImproperlyConfigured` ("SECRET_KEY is not set. Put it
  in Backend/.env ... or set DEBUG=1 on a development machine."). With DEBUG=1 and no key, a fixed
  `django-insecure-...` development key is used; its prefix makes `check --deploy` warn if it ever reaches a server.
- `ALLOWED_HOSTS`: comma-separated list, spaces and empty entries ignored; empty by default.
- With DEBUG false: `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_SECONDS`
  (one year by default, `SECURE_HSTS_SECONDS` in the `.env` to change it, a wrong value is refused),
  `SECURE_HSTS_INCLUDE_SUBDOMAINS` and `SECURE_HSTS_PRELOAD`. With DEBUG=1 they keep Django's defaults (off: the
  development server has no HTTPS). `SESSION_COOKIE_HTTPONLY` and the 1-hour session were already there.
- The `.env` is loaded first (real environment variables still win over it).
- `.env.example`: security section (`DEBUG=0`, empty `SECRET_KEY` with the command that generates one,
  `ALLOWED_HOSTS`, `SECURE_HSTS_SECONDS`), and `CONFIRMATION_LINK_BASE_URL` in HTTPS for production.

**Tests and CI**
- New `config/settings_test.py` (`pytest.ini` points to it): the normal settings with DEBUG false and a
  throwaway key made for each run, whatever the developer's `.env` says. The tests run with the production
  security settings on every machine; the database still comes from the `.env` (SQLite or MySQL).
- `tests/test_step07b_security_settings.py` (29 tests): each test loads a copy of `settings.py` from an empty
  folder, so the real `.env` is never read, and puts the environment back afterwards. Covers the refusal
  without key, DEBUG values, the development key, hosts, HTTPS settings on/off, HSTS duration, the `.env`
  file and its priority, the middleware order; plus one test that runs `manage.py check --deploy
  --fail-level WARNING` with production variables in a subprocess.
- CI: a step writes a random `SECRET_KEY` (made for the run) and `ALLOWED_HOSTS=ci.example.tn` to the job
  environment, so `makemigrations --check` runs with the production settings; new step
  `python manage.py check --deploy --fail-level WARNING`.

**Consequence for the team:** `python manage.py ...` no longer starts without a `.env` (or variables). On a
development machine: copy `.env.example` to `.env` and set `DEBUG=1`. `pytest` needs nothing.

**Not done on purpose:** `ROOT_URLCONF`, `TEMPLATES`, static files, `wsgi.py` (with the web pages);
`SECURE_PROXY_SSL_HEADER` and `CSRF_TRUSTED_ORIGINS` (depend on the deployment, see questions).

**Open questions**
1. Deployment: behind a reverse proxy (nginx, a hosting platform) that does the HTTPS? Then
   `SECURE_SSL_REDIRECT` loops forever unless `SECURE_PROXY_SSL_HEADER` is set, and the login lockout sees the
   proxy's address (question 1 of Step 2). Same answer settles both.
2. HSTS: one year with `includeSubDomains` and `preload` (needed for a clean `check --deploy`). Browsers then
   refuse plain HTTP for the domain and its subdomains for a year. Start with `SECURE_HSTS_SECONDS=3600` on
   the first deployment?
3. Should an empty `ALLOWED_HOSTS` with DEBUG false also refuse to start? Today Django answers 400 to every
   request and `check --deploy` warns.
4. The future page tests will run with `SECURE_SSL_REDIRECT` on: use `client.get(url, secure=True)`. OK, or
   turn the redirect off in `settings_test.py`?
5. The README "Getting started" does not mention the `.env` yet. Update it with the web step?

**Result:** ruff, ruff format and bandit clean; `makemigrations --check` clean (with production variables and
with DEBUG=1); `check --deploy --fail-level WARNING` with production variables: no issues; 555 tests green +
2 skipped (the two concurrency tests, SQLite).
