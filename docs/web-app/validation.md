# Étape 5: validation

## Results of the runs (2026-12-27, after Step 20)

| Check | Result |
| --- | --- |
| `pytest` on MySQL | 1,555 passed, 13 `perf` tests left out |
| `pytest` on SQLite | 1,551 passed, 4 skipped (row locks) |
| `pytest -m perf` | 13 passed |
| `ruff check`, `ruff format --check`, `bandit` | clean |
| `check --deploy --fail-level WARNING`, `makemigrations --check` | no issue, no change |
| `npm run lint`, `npm run build` | clean |
| `npm test` (Vitest, React Testing Library, MSW) | 78 passed |
| `npm run e2e` (Playwright, Chromium) | 24 passed |
| `npm audit` | 0 vulnerabilities |

The CI workflow was extended but has not run: nothing was pushed.

The CI workflow was not changed by Step 20.

## Home page (Lighthouse 12, desktop preset)

| Category | Score |
| --- | --- |
| Performance | 100 |
| Accessibility | 100 |

First and largest contentful paint 0.7 s, total blocking time 0 ms, layout shift 0. Measured against
Django's development server on the same machine (no compression, no network delay).

## Step 20 requirements

| Asked | Proof |
| --- | --- |
| Public home page, no sign-up, logged-in variant | `home.test.tsx`, `e2e/home.spec.ts` |
| Public figures of the year: no login, read only, cached, no personal data | `tests/api/test_public_figures.py`, `test_access.py`, `home.test.tsx`, `e2e/home.spec.ts` |
| Contact section hidden until the details are set | `home.test.tsx`, `e2e/home.spec.ts` |
| Transitions cut under reduced motion | `motion.test.tsx`, `home.test.tsx`, `dashboard.test.tsx` |
| Polling, paused when hidden, confirmation toast | `poll.test.tsx`, `e2e/interactive.spec.ts`, `test_step20_background_reads.py` |
| Instant search, chips, address | `stock.test.tsx`, `e2e/interactive.spec.ts`, `tests/api/test_stock.py` |
| Command palette and shortcuts | `palette.test.tsx`, `e2e/interactive.spec.ts` |
| Dashboard cards and chart | `dashboard.test.tsx`, `tests/api/test_dashboard_figures.py` |
| Statistics drill-down | `other.test.tsx`, `tests/api/test_statistics_lists.py` (each list has the size of its bar) |
| Item timeline | `stock.test.tsx`, `tests/api/test_stock.py` |
| Live validation, unsaved warning, 409 dialog | `forms.test.tsx` |
| Optimistic read marks | `notifications.test.tsx` |
| Empty states, offline banner | type of `EmptyState` (next step required), `offline.test.tsx` |
| Result on the confirmation page | `other.test.tsx`, `design.spec.ts` |

The 13 Gherkin scenarios still pass. New endpoints on 10,020 items (SQLite): `statistics/monthly/`
21 ms, `statistics/details/` 7 ms.

## Response time with more than 10,000 items

`seed_demo --items 10000` on SQLite, on the development machine, one user at a time. Not measured on
MySQL, nor under load.

| Page (browser, until shown) | Time | | API request | Time |
| --- | --- | --- | --- | --- |
| Dashboard | 261 ms | | `dashboard/` | 13 ms |
| Stock | 213 ms | | `stock/`, `stock/?page=50` | 6 ms, 9 ms |
| Search by keyword | 108 ms | | `search/` with keyword and property | 29 ms |
| Offers | 256 ms | | `items/<ref>/` | 3 ms |
| Redistributions | 216 ms | | `statistics/?year=` | 32 ms |
| Statistics | 216 ms | | `lookups/` | 2 ms |

## Gherkin scenarios in the browser

The 13 scenarios of `docs/gherkin-traceability.md` pass through the web application:
`e2e/login.spec.ts` (3), `e2e/verification.spec.ts` (6), `e2e/redistribution.spec.ts` (2),
`e2e/search.spec.ts` (2). Data is prepared, and time made to pass, through `manage.py shell`.

## Functional requirements

`e2e/` and `src/` are in `Frontend/`, `tests/` in `Backend/`.

| Requirement | Proof | Result |
| --- | --- | --- |
| FR01 Fast sorted list of the stock | `tests/api/test_stock.py` (pages, query counts), `design.spec.ts`, timings above | Met |
| FR02 A4 page per item | `tests/test_step11_pdf.py`, `tests/api/test_stock.py::test_the_stock_pdfs` | Met |
| FR03 Unique reference | `tests/test_step06_stock.py` (concurrency on MySQL), `verification.spec.ts` "All parties confirm" | Met |
| FR04 Statistics | `tests/test_step12_statistics.py`, `tests/api/test_statistics_notifications.py`, `other.test.tsx` | Met |
| FR05 Printable documents | `tests/test_step11_pdf.py`, `downloads.spec.ts` | Met |
| FR06 Backup and annual report | `tests/test_step13_backup.py`, `tests/api/test_administration.py` (restore, report) | Met |
| FR07 Record every offer | `tests/api/test_offers.py::test_record_an_offer`, `offers.test.tsx` | Met |
| FR08 Traceability | `tests/api/test_stock.py::test_the_item_sheet_has_its_history`, `redistribution.spec.ts` | Met |
| FR09 Authentication and accounts | `login.spec.ts`, `tests/api/test_session.py`, `test_administration.py`, `tests/test_step19_account_safeguards.py` | Met |
| FR10 Shuttle sheets | `tests/api/test_offers.py::test_the_documents_are_pdfs`, `test_redistributions.py` | Met |
| FR11 A4 PDF export | `tests/test_step11_pdf.py`, `downloads.spec.ts` | Met |
| FR12 Double verification | `verification.spec.ts`, `redistribution.spec.ts` | Met |
| FR13 Secure links and their status | `tests/api/test_confirmation.py`, `verification.spec.ts` | Met |

## Non-functional requirements

| Requirement | Proof | Result |
| --- | --- | --- |
| Consistent, responsive web interface | `design.spec.ts`: every page at 375 and 1440 px, no sideways scroll, WCAG A/AA by axe in both themes | Met (automatic checks; no user testing) |
| Online help page | `/app/help`, from the top bar: a few lines per module and a short FAQ; `session.test.tsx`, `design.spec.ts` | Met in the web application (the Django pages have none) |
| Recent browsers | Browser tests in Chromium only | Partly: Firefox and Edge not tested |
| Intranet, HTTPS | No external font or CDN; `check --deploy`; `tests/test_step07b_security_settings.py` | Met |
| Python, Django, MySQL | Unchanged | Met |
| Reliability, automatic backups | Transactions in the services; `backup_database` by cron | Met as before (the cron is set by the operator) |
| Usable with basic office skills | Labels, inline errors, confirmations before irreversible actions | Not tested with users |
| Answers under 2 seconds | `search.spec.ts`, `tests/test_step19_performance.py` | Met (conditions above) |
| Security (authentication, hashing, roles, sessions, OWASP) | `test_access.py`, `test_session.py`, `code-review.md` | Met for the checks listed; no penetration test |
| Concurrency without data conflicts | Row locks (`test_step06_stock.py`, `test_step08_redistributions.py`); versions of offers and lines (`test_step19_optimistic_locking.py`) | Met for offers and their lines; accounts and reference lists: the last save still wins |
| Availability in working hours | A matter of hosting | Not testable here |
| Traceability that cannot be deleted | `tests/test_step06_stock.py` (history is append-only) | Met |
| Links personal, single-use, expiring | `tests/test_step03_confirmation.py`, `verification.spec.ts` "Expired link" | Met |
| Personal data: members only | `test_access.py`, `test_confirmation.py` | Met |
| Personal data: kept for a limited period | None: nothing removes the data of donors and beneficiaries | **Not met, waiting for the client** (how long, and what happens then) |

## Screenshots

`docs/web-app/screenshots/`: every page on a desktop (`name.png`), a phone (`-phone`) and in the dark
theme (`-dark`). Written by `SCREENSHOTS=1 npm run e2e`.
