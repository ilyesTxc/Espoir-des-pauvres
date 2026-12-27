# Step 20: public home page and a more interactive application

## Asked

A public home page before the login, and a member application with transitions, live updates,
instant search, a command palette, an interactive dashboard and statistics, a timeline, better forms,
optimistic read marks, empty and offline states and a clearer confirmation page. No sign-up, no
change to models, services, permissions or business rules, no external resource; do not push.
(The team later allowed one service change, below.)

## Done

Everything above, one commit per item. No migration, no new dependency (neither an animation nor a
chart library: CSS and SVG were enough). Details in `docs/web-app/design.md` and `validation.md`.

**Branch:** the brief said to start from `main`, but `main` stops at Step 18b and has no web
application. `step-20-landing-interactive` starts from `step-19-web-app`.

## Choices and why

- **The home page is `/app/`**, the dashboard `/app/dashboard`. `/` stays the Django home.
- **Background reads do not renew the session** (`app/middleware.py`): without this, polling would
  have cancelled the one-hour inactivity rule. The middleware list of `settings.py` changed.
- **Read-only additions to the API** where the existing endpoints had no data: offers per month,
  the list behind a bar, two search filters, a status filter for redistributions.
- **The server stays the judge of forms:** the rules repeated in `lib/rules.ts` only show messages.
- **A conflict is a dialog** with "Reload"; the member may put it aside and keep the text.
- **"Yearly figures are drawn up"** rather than "published": the specification does not say that
  they are made public.

Existing tests changed:

| Test | Change | Reason |
| --- | --- | --- |
| `test_step07b_security_settings.py`, middleware order | the session middleware is the subclass | polling |
| `tests/api/test_session.py`, lookups | two more lists, one more query | search filters |
| `session.test.tsx`, `e2e/search.spec.ts`, `e2e/design.spec.ts` | the dashboard's address | home page |

## The team's answers

| Question | Answer | What was done |
| --- | --- | --- |
| Account request form? | No. | Nothing: there is no sign-up and no form. |
| Public figures on the home page? | Yes. | `GET /api/public/figures/`: offers received and items redistributed this year, cached 10 minutes, no personal data. The section shows when one of the two is not zero. |
| Contact details? | Hide the section until they are set. | Empty values in `Frontend/src/config/site.ts`; no section and no placeholder. |
| Home page at `/`? | Keep `/app/`. | Nothing. |
| "Published" figures? | Keep "drawn up". | Nothing. |

Also asked: the search result has a public method, `narrowed(place=, status=)`, for the two filters.
This is the only service change of the step. No migration and no new dependency.

One more existing test changed: `tests/api/test_access.py`, because `public/figures/` joins the list
of public routes.

Still needed from the team: the address, phone and email of the association.
