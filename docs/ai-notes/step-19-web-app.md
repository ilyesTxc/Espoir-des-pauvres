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
- **No model, no service and no migration changed.**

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
- **The confirmation links still open the Django page by default**; `CONFIRMATION_LINK_BASE_URL`
  chooses the new one (`run_demo.sh` does).
- **"History" of an offer** is read as every round of confirmations.
- **axe** (`@axe-core/playwright`, development only) added to check contrast and accessibility.

## Questions

1. Should confirmation links open the new page (`/confirm/`) by default? If so, when are the Django
   pages retired?
2. The specification asks for an online help page; there is none. Is it wanted?
3. How long are personal data of donors and beneficiaries kept? Nothing removes them.
4. Two members can correct the same record and the last one wins. Is that acceptable, or should a
   version be added to the models?
5. May an administrator deactivate their own account?
6. Is "history" of an offer the confirmation rounds, or should it also list corrections?
7. Errors of the offer service about lines do not say which line. Is a message for the whole list
   enough?

The `TODO(question)` points of the code were not answered; the web application did not need any of
them decided.
