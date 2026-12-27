# Étape 4: code review

Review of the generated code for functional errors, validation errors, robustness and security.
"Found by" says how each problem showed up.

## Findings corrected

| # | Kind | Finding | Fix | Found by | Test |
| --- | --- | --- | --- | --- | --- |
| 1 | Robustness | A double click recorded an offer twice when the server answered between the two clicks: the button was enabled again and the submission key renewed. | `useSubmit` does not resend identical data within one second of a success. | component test | `offers.test.tsx` |
| 2 | Validation | A JSON value of an unexpected type (number or list as a date, list as the destination) answered **500** on three endpoints, one of them public (`confirmations/<token>/sale/`). | Values reach the Django forms as text; a wrong container is a 400 naming the field. | a probe sending wrong types to every POST and PUT | `test_input_types.py` |
| 3 | Robustness | A PDF or backup link saved an error answer (session ended, damaged backup) to disk as if it were the file. | `download()` fetches first and shows the message. | reading the code | `download.test.tsx`, `downloads.spec.ts` |
| 4 | Robustness | On an expired session two redirections competed and the "session has ended" message could be lost. | One redirection path in `Protected`. | component test | `session.test.tsx` |
| 5 | Functional | While a record loaded, the sheet of the previous one could stay under the new address. | Previous data is kept only between pages and filters of one list. | reading the code | `hooks.test.tsx` |
| 6 | Functional | The search offered an operator `!=` that the service does not have. | Removed. | comparing with `search_service.py` | `stock.test.tsx` |
| 7 | Accessibility | After choosing a page in the phone menu, focus did not reach the new page. | Close the dialog before moving the focus. | browser test | `design.spec.ts` |
| 8 | Accessibility | The name of each destination card included its description. | Name and description separated. | browser test | `redistribution.spec.ts` |
| 9 | Display | Long labels of the statistics bars were cut. | They wrap. | screenshot | |
| 10 | Security | `npm audit`: one critical and one high advisory in the test tools (vitest 3, jsdom 26). Not shipped in the application. | vitest 5, jsdom 29. | `npm audit` | CI runs `npm audit` |

## Security checks

| Check | Result |
| --- | --- |
| CSRF on every change, public endpoints included | Enforced by Django's middleware; refused requests answer 403 in the error shape (`test_session.py`, `test_confirmation.py`). |
| Session cookie | `HttpOnly`, `SameSite=Lax`; `Secure` and HSTS in production (`check --deploy`: no issue). The CSRF cookie is readable by the script, as Django intends. |
| Permission on every endpoint | A test walks every route: anonymous 401 except login, csrf and the confirmation links; member 403 on administration (`test_access.py`). |
| Public confirmation | No contact detail, no token in the answers, unknown 404, expired or cancelled 410, answered 409 (`test_confirmation.py`). |
| Passwords | Never in an answer; none in `Frontend/` source or bundle (searched); end-to-end runs draw a random one. |
| Injection, XSS | ORM queries only; no `dangerouslySetInnerHTML`; links from the server are shown as text. |
| Open redirect after login | Only addresses starting with `/app`. |
| Caching of personal data | Every API answer is `no-store`. |
| Dependencies | `npm audit`: 0 vulnerabilities. No new Python dependency. |
| Static analysis | `bandit`: clean; `ruff`: clean. |

## Findings not corrected

| Finding | Why, and what it would take |
| --- | --- |
| **Concurrent edits of accounts and reference lists: the last one wins.** Offers in progress and their lines are now protected by a version (409); changes of state were already safe (row lock). | The team asked for the records members correct, at least offers. The same field could be added to the other models. |
| No `Content-Security-Policy` header. | Never set by this project; it also concerns the Django pages. Worth adding in the web server. |
| The token of a confirmation link is part of its address, so it appears in the access logs of the server. | Same as the Django page. Links are single-use and expire after 7 days. |
| The pending links of the notification panel and the lookups are not paginated. | As the existing page and forms. |

## Corrected after the team's answers

- Two corrections of one offer or line no longer overwrite each other: a save from an older version
  is refused (409) in the Django pages and the API.
- An administrator can no longer deactivate their own account or the last active administrator.
- The edit page of the web application no longer fills its form from an earlier visit's cache.

## Step 20

### Findings corrected

| Finding | Fix | Found by | Test |
| --- | --- | --- | --- |
| **Security.** A page polling every 30 s would have renewed the session for ever (`SESSION_SAVE_EVERY_REQUEST`): a forgotten screen would stay logged in. | Background reads carry `X-Background: 1`; the session middleware does not save for them. | reading `settings.py` before writing the poll | `test_step20_background_reads.py` |
| The hidden table of the monthly chart made the phone page scroll sideways (a table ignores `width: 1px`). | The wrapper is hidden instead. | `design.spec.ts` | same |
| The API imported `app.models`. | Through `app/forms.py`. | `test_architecture.py` | same |
| The place and status filters of the search read two private attributes of `SearchResults`. | A public method, `narrowed()`. | review, then the team | `test_step07_search.py` |
| The home page showed placeholder contact details. | The section is hidden until real values are set. | the team | `home.test.tsx` |

### Findings not corrected

| Finding | Why, and what it would take |
| --- | --- |
| The figures of the home page are public: anyone who reaches the server reads how many offers arrived and items left this year. | Asked by the team. Two counts, nothing about a person. |
| The JavaScript is one file (465 kB, 145 kB compressed): a visitor of the home page downloads the member application too. | Lighthouse still scores 100 on the measured setup. Splitting it is a few `lazy()` calls, if the network is slow. |
| The unsaved-changes warning covers the offer, line and redistribution forms, not the decision, the administration or the password forms. | Those named by the brief; the others are short. |
| After an hour without activity, the next poll sends the member to the login page even in the middle of typing; the text is lost. | It was already lost at the next save. A draft kept in the browser would change this, and would keep personal data there. |
| The lists by category match the category's name: two categories with one name would share a list. | The figures are given by name; matching by key needs the service to return it. |
| Lists (offers, redistributions) and the item sheet are not polled. | Not asked: notifications, detail pages and dashboard are. |
