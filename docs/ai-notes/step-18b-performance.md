# Step 18b: performance and hygiene fixes

**Asked:** fix seven problems found by a code review, one commit each with a test that fails before and
passes after, change nothing else, report questions instead of guessing.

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

## Questions for the team

1. **Index on status and expiry.** `status` is in the offer table and `expires_at` in the order table, so
   one index cannot hold both: each has its own. Should `Redistribution.status` be indexed too? It was not
   asked.
2. **Stock PDF.** It still prints every item: 3.7 s at 10,000 items and 29 s at 50,000 (SQLite). Split it
   by place, limit it, or keep it? The item list on an offer sheet is not paginated either.
3. **Home page.** It still loads every redistribution to count the waiting ones. Fine with 1,000, but it
   grows with the history. Change it?
4. **2-second test.** It measures real time. It once reported 2.80 s for the search on a loaded machine and
   passed in the three runs after. Keep it in the normal run and in CI, or run it apart?
5. **Offer references.** No list is ordered by offer reference (offers are listed by date, then entry
   order), so `O-2026-999` needed no change. Is that the wanted order?
6. **Demo password.** The presentation front end (`Frontend/src/data.ts`) displays `demo-password-1`. It does
   not follow `DEMO_PASSWORD`.
7. **Reverse proxy.** If HTTPS ends at a proxy in front of Django, `SECURE_SSL_REDIRECT` needs
   `SECURE_PROXY_SSL_HEADER`, or the site redirects in a loop. How will it be deployed?
