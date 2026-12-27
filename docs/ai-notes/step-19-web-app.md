# Step 19: the web application

## Asked

Replace the presentation website in `Frontend/` by a real web application connected to the Django
backend, with a JSON API under `/api/`, in the five steps of the course brief (design, code,
refactoring, review, validation). Keep the tests green, the performance work of Step 18b and the
Django pages; change no model or service; show no password; do not push.

## Done

- **API** (`app/api/`): session, offers, stock, search, redistributions, statistics, notifications,
  administration, public confirmation, lookups.
- **Application** (`Frontend/`): React 19, TypeScript, Tailwind 4, React Router, TanStack Query. The
  presentation pages are removed.
- **Served by Django** under `/app/` and `/confirm/<token>`; `run_demo.sh` builds and serves it.
- **Documents** in `docs/web-app/`: design, refactoring, code review, validation, AI usage log.
- **No model, no service and no migration changed** in this first pass; the team's answers below
  changed some.

Changes to existing files of `Backend/`:

| File | Change | Reason |
| --- | --- | --- |
| `app/views/offers.py`, `confirmation.py`, `search.py`, `redistributions.py` | four private helpers made public | reused by the API instead of copied |
| `app/views/once.py` | the submission key may come in the `X-Submission-Key` header | a JSON request has no form field |
| `config/urls.py` | `/api/`, `/app/`, `/confirm/` | new interface |
| `config/settings.py` | JSON answer for a refused CSRF token; `FRONTEND_DIST`; optional `SQLITE_PATH` | API errors; serving the build; tests that do not touch the developer's database |
| `app/management/commands/seed_demo.py` | `--items N`; prints the whole donor link | measure the response time |
| `tests/test_step17_review.py` (existing test) | `spa` and `spa_confirm` added to the public addresses | they serve an empty page shell, without data |

## Choices and why

- **Plain Django views, not Django REST Framework:** validation already lives in the forms and
  services; serializers would state it twice. No new dependency.
- **`/app/` for the application:** `/`, `/offers/`, `/search/` are the Django pages, which stay.
- **No form library:** a small hook (`useFields`) is enough.
- **No background refresh:** it would keep the one-hour session open for ever. The unread count
  changes when the member acts or reloads.
- **Built files under `/static/spa/`,** dev server with a proxy: one origin, so no CORS and no
  `CSRF_TRUSTED_ORIGINS`.
- **The confirmation links open the new page** (answer 1); `CONFIRMATION_LINK_BASE_URL` can still
  point to the Django page.
- **"History" of an offer** is read as every round of confirmations.
- **axe** (`@axe-core/playwright`, development only) added to check contrast and accessibility.

## Questions and answers

| Question | Answer of the team | Done |
| --- | --- | --- |
| 1. Should links open `/confirm/` by default? | Yes; keep the Django pages | default changed; without a built application the address redirects to the Django page |
| 2. Is the online help page wanted? | Yes, short | `/app/help`, from the top bar |
| 3. How long are personal data kept? | A question for the client; implement nothing | listed in `validation.md` as not met, waiting for the client |
| 4. Is "last save wins" acceptable? | No: optimistic locking | version on `Offer` and `OfferLine`, refused with 409 |
| 5. May an administrator deactivate their own account? | No, nor the last active administrator | refused in the service, shown in both interfaces |
| 6. Is "history" the confirmation rounds? | Yes, keep | nothing to change |
| 7. One message for errors on the lines? | Keep | nothing to change |

**Migration added: `0014_offer_and_line_version`.** Every developer must run
`python manage.py migrate` from `Backend/`.

### Changes to `Backend/` for the answers

| File | Change | Reason |
| --- | --- | --- |
| `config/settings.py`, `config/urls.py`, `app/views/spa.py` | default link address `/confirm/`, with a fallback | answer 1 |
| `app/models/offer.py`, `offer_line.py`, migration 0014 | `version` | answer 4 |
| `app/exceptions.py` | `StaleRecord` | answer 4 |
| `app/services/offer_service.py` | the three corrections check and raise the version | answer 4 |
| `app/forms.py`, `app/views/offers.py`, `templates/offers/edit.html`, `line_edit.html`, `app/api/offers.py` | the version is sent back; 409 | answer 4 |
| `app/services/auth_service.py`, `app/views/administration.py` | two refusals of a deactivation | answer 5 |

Existing tests changed:

| Test | Change | Reason |
| --- | --- | --- |
| `test_step09_web_base.py`, the link in the email | expects the `/confirm/` address | answer 1 |
| `test_step17c_offers.py`, `tests/api/test_offers.py` | corrections and removals send the version | answer 4 |
| `tests/api/conftest.py` | `delete` sends JSON, like `put` | a removal now has a body |

### How the versions work

- The version is **required** by the pages and the API. The service takes it as an option, so that
  internal callers and the earlier service tests are unchanged.
- A donor is shared by their offers: correcting the donor raises the version of all of them.
- Lines have their own version. Accepting an offer raises the offer's version.
- Adding a line needs no version: it overwrites nothing.
- A backup made before migration 0014 restores with every version at 1.
