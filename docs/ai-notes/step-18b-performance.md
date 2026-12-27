# Step 18b: performance and hygiene fixes

**Asked:** fix seven problems found by a code review, one commit each with a test that fails before and
passes after, change nothing else, report questions instead of guessing. The team's answers to those
questions, and what they changed, are at the end.

## How the timings were taken

10,000 and 50,000 items (about 79 % still present) in 5 places and 20 categories, 1,001 offers and 1,000
redistributions. Django test client, no network or browser rendering, median of 3 requests, on a development
machine. MySQL (the production database) was measured in a temporary test database, on an export of each
commit.

## MySQL, 50,000 items (seconds)

| Page | Before | Fix 1 | Fix 2 | Fix 3 | Fix 4 | Fix 5 |
| --- | --- | --- | --- | --- | --- | --- |
| Stock | 12.28 | 2.14 | 0.29 | 0.29 | 0.29 | 0.30 |
| Search, every item | 2.31 | 3.27 | 0.20 | 0.21 | 0.20 | 0.20 |
| Search by property (`width > 150`) | 2.25 | 2.22 | 1.23 | 0.19 | 0.20 | 0.25 |
| Offers, all | 0.053 | 0.057 | 0.015 | 0.014 | 0.030 | 0.021 |
| Redistributions | 0.087 | 0.080 | 0.017 | 0.016 | 0.037 | 0.029 |
| Home | 0.55 | 0.045 | 0.043 | 0.037 | 0.052 | 0.059 |
| Statistics (computation) | 0.39 | 0.37 | 0.36 | 0.36 | 0.35 | 0.33 |

Fix 1 did not touch the search: its 3.27 s is measurement noise. Small differences between columns are
noise too.

## MySQL, 10,000 items (seconds)

| Page | Before | After fix 5 | Queries before → after | Size before → after |
| --- | --- | --- | --- | --- |
| Stock | 2.80 | 0.08 | 7,858 → 9 | 1.50 MB → 0.01 MB |
| Search, every item | 0.34 | 0.09 | 7 → 8 | 1.58 MB → 0.02 MB |
| Search by property | 0.26 | 0.11 | 7 → 8 | 0.80 MB → 0.02 MB |
| Home | 0.14 | 0.04 | 16 → 11 | unchanged |

At 50,000 items the stock page went from 39,329 queries and 7.5 MB to 9 queries and 0.01 MB.

## SQLite, 50,000 items (seconds)

| Page | Before | Fix 1 | Fix 2 | Fix 3 | Fix 4 | Fix 5 |
| --- | --- | --- | --- | --- | --- | --- |
| Stock | 7.24 | 1.90 | 0.029 | 0.027 | 0.032 | 0.027 |
| Search, every item | 1.89 | 2.05 | 0.027 | 0.020 | 0.025 | 0.019 |
| Search by property | 1.52 | 1.53 | 0.69 | 0.13 | 0.14 | 0.13 |
| Home | 0.38 | 0.022 | 0.021 | 0.020 | 0.021 | 0.019 |

Indexes alone (SQLite, 50,000 items, milliseconds): count of the items in stock 2.3 → 1.0, statistics
154 → 146, expiry query 0.6 → 0.4. Their effect is small at this size.

Fixes 6 and 7 do not change performance.

## What was done

1. `items_in_stock()` loads the category and the place; `stock_by_place()` reads all items in one query.
   The home page now counts items in the database: with the added joins, loading them all to count them
   had become twice as slow.
2. 50 rows a page on search, stock, offers and redistributions. On the stock page the places keep their
   order, the menu lists all of them with their full count, and the PDF still prints everything.
   `SearchService.search` returns a sequence that reads only what is used, not a list.
3. The property comparisons stay in Python (only real numbers compare, the same on every database), but
   run after the other filters on the key and properties only; only the items of the page are built.
4. Item references are listed by length, then text: `REF-9999` before `REF-10000`. No reference changes and
   no migration.
5. Migration `0012_performance_indexes`.
6. Demo files and front end tracked, `.gitignore` completed, `DEMO_PASSWORD` (default `demo-password-1`),
   `# nosec B105` on the development-only `SECRET_KEY` placeholder.
7. `check --deploy` already passed with `DEBUG`, `SECRET_KEY` and `ALLOWED_HOSTS` from the environment. The
   variables are now documented and a test keeps the check passing.

The tests are in `Backend/tests/test_step18b_performance.py`. Bandit was run on `app`, `config` and
`manage.py` (the tests use `assert`, which bandit flags).

## Follow-up: the team's answers

| Question | Answer | What was done |
| --- | --- | --- |
| Index on `Redistribution.status` | Yes | Migration `0013_redistribution_status_index`. |
| Stock PDF | One per place, keep the full one | "Print this place" on each place (`/stock/places/<id>/pdf/`); the full PDF is "Print all places as PDF". The offer item list is unchanged. |
| Home page count | In the database | No redistribution is loaded to count the waiting ones. |
| 2-second tests | Run apart | Marked `perf`, not in the default run; CI job `backend-perf`, which does not block. |
| Offer order | Keep (date, then entry order) | No change. |
| Demo password on the front end | Leave it, the front end will be replaced | No change. Rule for new pages: never show a password. |
| Reverse proxy | None for now | `SECURE_PROXY_SSL_HEADER=1` can be set; off by default. |

Timings after these changes (SQLite):

| | 10,000 items | 50,000 items |
| --- | --- | --- |
| PDF of one place (1,575 / 7,882 items) | 0.53 s | 3.8 s |
| PDF of the whole stock | 2.6 s | 22.9 s |
| Home page (1,000 redistributions) | 0.003 s (was 0.02) | 0.004 s (was 0.02) |

The PDF of a place still grows with the place: one place holding most of a large stock takes about as long
as the full PDF.

The real-time tests are three: the lists with 50,000 items, the search with 1,000 items (step 17) and the
search by property (Gherkin). The last two were split, so that their functional checks stay in the default
run. Run them with `pytest -m perf --no-cov`.

The current presentation front end (`Frontend/`) still shows the demo password; its replacement must not.
