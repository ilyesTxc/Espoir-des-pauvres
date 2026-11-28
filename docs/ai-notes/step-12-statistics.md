# Step 12: StatisticsService and the statistics page

**Asked:** implement `StatisticsService` (no `NotImplementedError` left): yearly figures from the design (offers
received, accepted, refused and expired; items entered; items gone per type of redistribution; what the
specification asks); expired orders are counted; a statistics page with the choice of the year and the PDF export
through `PdfService`; tests on a prepared year checking every figure. A statistic that is not defined is not
invented: `TODO(question)`. `docs/specifications.md` does not exist; the figures of sequence diagram 5 are used.

**Figures** (`app/services/statistics_service.py`, `compute(year)` gives them all, as in sequence 5)
- `offers_received(year)`: received, accepted, refused, expired, pending (they add up to the received ones).
- `acceptance_ratio_by_category(year)`: per category, offers received / accepted / refused / expired and the
  ratio accepted / received.
- `donors_count(year)`: different donors with an offer received in the year.
- `beneficiaries_count(year)`: different people who received an item (direct gift beneficiaries and garde-meuble
  collectors) through a redistribution done.
- `items_entered(year)` (added, asked by Step 12): items entered in the stock, by category.
- `outflows_by_destination(year)`: per type of redistribution, the items gone (done), refused, expired, waiting,
  and the estimated and obtained amounts (bi-annual sale: obtained; dépôt-vente: paid back once sold).
- `main_categories_in_stock(year)`: categories of the stock at the end of the year (today for the current year).
- `stock_evolution(year)`: month by month, items entered, items gone and the stock at the end of the month
  (months not started yet left out).
- `years()` and `sections(year, parts)`: the years with data, and the chosen parts as tables (title, columns,
  rows), shared by the page and `PdfService.statistics_report`.

**Definitions used** (written in the module docstring; the open ones are questions below)
- An offer counts in the year of its reception date, a redistribution in the year of its date.
- What became of an offer is its status today; accepted = every party confirmed (CONFIRMED, RECEIVED).
- The stock at a date = items entered by then and not gone (no LEFT entry in their history by then); items at a
  dépôt-vente are in it (answer 4 of Step 6). Expired and refused orders are counted (they are never deleted).

**Page** (`/statistiques/`, member only): a year chosen in a list (the years with data, the current one by
default), the seven parts as tables, a bar chart of the stock at the end of each month (CSS only, no JavaScript),
and "Imprimer en PDF" with a tick box per part ("select all or part", sequence 5). `/statistiques/pdf/` returns
the A4 PDF; nothing ticked prints a report that says so; an unknown year goes back to the page with a message.
The placeholder page of Step 9 is removed (no module waits for its screens any more).

**Tests:** `tests/test_step12_statistics.py` (28 tests). A whole year is prepared through the real services (6
offers, one received in 2024 and delivered in 2025, an expired one, a refused one; 8 redistributions of the four
kinds, done, refused by the party, expired, waiting; a deposit sold), then every figure is checked, plus the year
attribution, the current and future years, the tables, the page, the chart, the PDF of chosen parts and the
access rules. The year is rebuilt for each test, which adds about 8 seconds to the suite.

**Other changes:** `StatisticsForm` in `app/forms.py`; `pdf_response` (was `_pdf`) shared by the PDF views;
`test_structure.py` (the statistics methods take the year now).

**Open questions (`TODO(question)` in the code)**
1. Year of an offer or a redistribution: its reception date / its date (current), or the date of the decision or
   of the confirmation?
2. "Accepted": only when every party has confirmed (current), or as soon as the member says "Oui" (it may then
   expire)?
3. Per category: an offer with lines in two categories counts once in each, and a subcategory is its own row.
   Count lines or units (quantities) instead? Add the subcategories to their parent?
4. Beneficiaries: do the garde-meuble collectors count (current)? Only redistributions done (current)?
5. "Value" of the outflows: the estimated amount, the obtained amount, or both (current)?
6. A deposit at a dépôt-vente counts as an outflow (activity 3) but its item stays in the stock (answer 4 of
   Step 6) until it is sold. Is that the wanted reading?
7. "Main categories in stock": how many? Every category is listed today, biggest first.

**Result:** ruff, ruff format, bandit and `makemigrations --check` clean; `check --deploy --fail-level WARNING`
with production variables: no issues; 857 tests green + 2 skipped (the two concurrency tests, SQLite);
`statistics_service.py` and the page 100 percent covered.
