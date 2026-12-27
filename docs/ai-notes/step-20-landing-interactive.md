# Step 20: public home page and a more interactive application

## Asked

A public home page before the login, and a member application with transitions, live updates,
instant search, a command palette, an interactive dashboard and statistics, a timeline, better forms,
optimistic read marks, empty and offline states and a clearer confirmation page. No sign-up, no
change to models, services, permissions or business rules, no external resource; do not push.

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

## Questions

1. **Account requests.** No sign-up and no request form were built. Is a "ask for an account" form
   wanted? Who would receive it?
2. **Live public figures** (offers received and items redistributed this year): should the home page
   show them? It needs a public endpoint with those two counts. The section is a placeholder that
   shows nothing.
3. **Contact:** what are the association's address, phone and email? Placeholders are in
   `Frontend/src/config/site.ts` and **visible on the home page**.
4. **Home at `/`?** It would move the Django home page (`home`, `/`) to another address: that touches
   `config/urls.py`, `LOGIN_REDIRECT_URL` and the logins that end there, the links of `base.html`,
   `403.html` and `404.html`, and the tests of the Django pages that open `/`. Not done.
5. May the home page say the yearly figures are "published"?
