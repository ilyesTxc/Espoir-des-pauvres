# Step 9: base of the web layer

**Asked:** `config/urls.py`, views in `app/views/`, templates in `app/templates/` (Django templates, HTML and CSS,
no JavaScript framework): login, logout, home page with a menu (Offres, Stock, Recherche, Statistiques,
Administration); the public confirmation page of a personal link (see the order, confirm, or refuse with a
reason) through `ConfirmationService`; every page but the link needs a logged-in member, the admin pages need
`is_admin`; CSRF on every form; simple responsive CSS; no business rule in the views. `docs/specifications.md`
does not exist; rules from activity 1, sequence 2 and the Gherkin "Log in".

**Implemented**
- Settings: `ROOT_URLCONF`, `TEMPLATES` (app templates; request, auth and messages context processors),
  `django.contrib.staticfiles`, `STATIC_URL`/`STATIC_ROOT` (`staticfiles/` git-ignored), `LOGIN_URL`,
  `LOGIN_REDIRECT_URL`, `WSGI_APPLICATION` and `config/wsgi.py` (for the production server).
- Addresses (French, as the interface): `/connexion/`, `/deconnexion/`, `/`, `/offres/`, `/stock/`, `/recherche/`,
  `/statistiques/`, `/administration/`, `/confirmations/<token>` (no final slash: exactly
  `CONFIRMATION_LINK_BASE_URL` + token, the address already written in the emails).
- Access (`app/views/access.py`): `member_required` (no member, expired session or deactivated member: login
  page then back to the asked page) and `admin_required` (a member gets the 403 page). Both ask
  `AuthService.current_member`.
- Login (`app/views/auth.py`) calls `AuthService.login`, so the per-IP lockout and the single message
  "Invalid username or password" apply. Back to the asked page only if it is on this site (`next` checked).
  Password hidden from error reports, page never cached.
- Logout is a POST button "Se déconnecter" in the top bar ("Quitter" no longer exists); a GET is refused (405)
  so another site cannot log a member out.
- Home: the menu in the top bar and as tiles. The module pages exist and say that their screens come with
  their own step.
- Confirmation page (`app/views/confirmation.py`): `ConfirmationService.load`, `confirm`, `refuse`. Shows the
  order (reference, dates, places; offer lines; the item for a redistribution), the expiry date and the two
  answers. The services' errors become pages: unknown link 404, expired or cancelled 410 ("This link has
  expired"), already answered 409; a refusal without reason shows the form again with the service's message.
  Not cached, `noindex`, no contact details of anybody.
- Templates: `base.html` (top bar, menu, messages), `auth/login.html`, `pages/home.html`, `pages/section.html`,
  `confirmation/page.html|done.html|closed.html`, `403.html`, `404.html`. Every form has `{% csrf_token %}`; values
  are escaped by Django (no `|safe`).
- `app/static/app/style.css`: colour variables, fluid layout, the top bar and the answer forms stack under
  640 px; no JavaScript.

**Tests:** `tests/test_step09_web_base.py` (54 tests) with an HTTPS client (the tests use the production settings,
answer to question 4 of Step 7b). Access refused when not logged in (every page), HTTP -> HTTPS, 403 for a member
on the administration, session over after 1 hour, deactivated member, login (success, wrong password, unknown
user, lockout, `next` on this site only, CSRF token required and checked against the Referer), security headers,
logout (POST only), and the confirmation page (no login needed, order shown, confirm, refuse with and without
reason, unknown/expired/answered/cancelled link, CSRF, a redistribution, each destination, the service called).

**Not done on purpose:** the screens of the modules (offers, stock, search, statistics, administration); the
notification panel page; the carrier's "confirm delivery" and the dépôt-vente's "confirm sale" on the link page
(the services exist: `confirm_delivery`, `confirm_sale`); serving the CSS in production (see question 3).

**Open questions**
1. Language: the interface is in French, but the messages of the services stay in English because the Gherkin
   asks for them ("Invalid username or password", "This link has expired"). Translate them (Django i18n), or
   write the Gherkin in French?
2. What may each party see on the public page? Today: dates, places, items, the name of the receiving person
   for a redistribution; no phone, email or address (`TODO(question)` in `app/views/confirmation.py`).
3. Production: who serves `/static/` (the web server after `collectstatic`, or WhiteNoise)? Linked to the reverse
   proxy question of Step 7b.
4. The Administration entry is shown to administrators only (members would get 403). OK?
5. Next screens: which module first (offers, then stock and search?), and the notification panel on the home page?

**Result:** ruff, ruff format, bandit and `makemigrations --check` clean; `check --deploy --fail-level WARNING`
with production variables: no issues; 689 tests green + 2 skipped (the two concurrency tests, SQLite); the
views 100 percent covered.
