# Step 18: redesign of the user interface

**Asked:** make the interface clear, modern, coloured and easy to read for members with basic office skills who
use it all day. Same pages, features, addresses, form fields, messages and permissions: only the presentation
changes. No JavaScript framework, no build step, no CDN, no external font or icon (intranet); plain HTML and
CSS, a small vanilla script only where it helps and the page works without it. A design system in `style.css`
(palette with AA contrast, one colour per status shown as a badge with text, spacing scale, components), a
navigation that collapses under 768 px without JavaScript, a home page with one coloured tile per module and the
counts already available, the pages restyled group by group (commit after each, tests green), a print
stylesheet, accessibility (one `<h1>`, landmarks, focus, labels, `aria-current`, errors tied to their field),
pages under 100 KB.

**Done** (8 commits, one per group, each with the whole suite green)
1. Base, login, password, 403/404, messages, home. Design tokens at the top of `app/static/app/style.css`
   (colours, semantic colours, module colours, spacing 4/8/12/16/24/32 px, type, radius, shadow) and the
   components: buttons (primary, `secondary`, `danger`, `link`, `small`, `large`), fields (visible label, help,
   error state with a ⚠ text marker), cards, tables (striped, sticky header inside their frame, `num` columns
   right-aligned, horizontal scroll), status badges, alerts, empty states, page heads with the main action on
   the right, back links. `base.html`: skip link, top bar (brand, the member's name with an initial, "Log out"
   always visible), left sidebar menu with icons and `aria-current="page"` on the current module; under 768 px
   it collapses behind a `<details class="menu-toggle">` whose `[open]` state shows the menu (CSS only, no
   script). Messages get `role="alert"` (errors) or `role="status"`. `includes/fields.html`: radio and checkbox
   groups in a `<fieldset>` with a `<legend>`, single checkboxes inline with their label, help and errors with
   the ids Django 6 already puts in each field's `aria-describedby` (`<id>_helptext`, `<id>_error`) and
   `aria-invalid`. `includes/icon.html`: a few hand-drawn inline SVG icons (no icon service).
2. Offers: filter on top in a card, status badges, an empty state with "New offer"; the new offer as three
   numbered blocks (donor, items, transport), each line a block "Line n" with its fields; `app/static/app/lines.js`
   (1.3 KB, `defer`) shows the lines one by one with "Add another line" (without JavaScript the 5 rows show, as
   before; a row with a value or an error always shows); offer sheet with the PDF buttons grouped under
   "Documents", the summary in two columns, confirmations with badges, a Cancel next to each save.
3. Stock: links to jump to each place, a card per place with its count, badges; item sheet with the actions as
   cards and the history as a timeline (`<time>`, event, detail, "By ...").
4. Search: the criteria in one card, the properties folded in a `<details>` that opens when a property name is
   used, "Clear"; "No item found" with "Show every item present" (`?keywords=`, the existing "list everything").
5. Redistributions: the four destinations as four coloured cards; the form with Cancel; badges on the list and
   the detail; empty state with "Open the stock".
6. Statistics: tables with every number right-aligned (`.stats`, no class added to the cells the tests read),
   one bar chart per table (`<meter>`, pure HTML and CSS) and the monthly stock chart also drawn with `<meter>`
   (no inline `style` left in any template); wide tables take the full row; a "Print / Export" button at the top
   (every part, the existing `statistics_pdf` without `sent`), the parts form stays at the bottom.
7. Notifications, administration, reference data: administration tabs with the current one marked, role and
   state of the accounts as badges, row actions grouped on the right, "New ..." buttons that jump to the form,
   empty states, a red "danger zone" around delete and restore.
8. Public confirmation page: a large green "I confirm" and a large red "I refuse" with the reason, side by side
   on a computer and stacked on a phone; the validity as a callout; a clear thank-you page. Still `noindex`, no
   contact details, CSRF on both forms.
- Print (`@media print`, A4): menu, buttons, forms and messages hidden; black on white; badges as outlined text.

**View and code changes (read-only, display only)**
- `app/views/pages.py`: `counts()` for the home tiles, from existing services only: offers to process
  (`OfferService.offers_to_process`), items present (`StockService.stock_by_place`), redistributions awaiting
  confirmation (`RedistributionService.to_follow`); the unread notifications were already in every page.
- `app/labels.py`: `TONES` and `tone()`, the colour of each status, next to the display names (one place).
- `app/templatetags/ui.py`: `{% status value "offer" %}` (the badge, escaped with `format_html`),
  `{% current_section %}` (the menu module of the page from its URL name) and `{{ rows|chart }}` (the bars of a
  statistics table: the second column, the "Total" row left out).
- No model, service, form, URL, permission or message was changed.

**Tests**
- `tests/test_step18_frontend.py` (125 tests): every status of the four lists has a tone, the badge escapes its
  text, the module of every page name, `aria-current`, the menu toggle without script, landmarks and one
  `<h1>`, name and "Log out" in the top bar, the home counts, no "Administration" for a member, every template
  keeps CSRF on its POST forms, no `|safe`, no inline `style`, extends `base.html`; then one or more checks per
  group (badges, empty states, the 5 line rows without script, grouped documents, the timeline, the search
  empty state and properties, the four destination cards, the chart filter, "Print / Export", the
  administration tab, the confirmation page).
- Changed: `tests/test_step12_statistics.py::test_the_page_draws_the_stock_month_by_month` asserted the inline
  `style="width: 29%"`; the width is now the `<meter>` value, so it asserts `min="0" max="100" value="29"`
  (same figure, the rule "no inline style" made the old markup impossible).

**Contrast** (WCAG 2.1, checked with the relative luminance formula; text needs 4.5:1, borders and focus 3:1)

| Pair | Colours | Ratio |
| --- | --- | --- |
| Body text / surface | #1e1b2e on #ffffff | 16.78 |
| Body text / page background | #1e1b2e on #f4f4fb | 15.33 |
| Muted text / surface | #4b5068 on #ffffff | 7.93 |
| Muted text / page background | #4b5068 on #f4f4fb | 7.25 |
| Link / surface | #4338ca on #ffffff | 7.90 |
| Link / page background | #4338ca on #f4f4fb | 7.22 |
| Link / striped row | #4338ca on #f7f7fc | 7.40 |
| Link, secondary button / tint | #4338ca on #eef0ff | 6.98 |
| Primary button | #ffffff on #4338ca | 7.90 |
| Primary button hover | #ffffff on #3730a3 | 9.93 |
| Danger button, unread badge | #ffffff on #b91c1c | 6.47 |
| Confirm button (public page) | #ffffff on #15803d | 5.02 |
| Sidebar text | #c7d2fe on #1e1b4b | 10.72 |
| Sidebar hover text | #ffffff on #1e1b4b | 15.99 |
| Sidebar current page | #ffffff on #4338ca | 7.90 |
| Top bar (gradient ends) | #ffffff on #312e81 / #4c1d95 | 11.42 / 10.95 |
| Member name, top bar | #e0e7ff on #312e81 | 9.27 |
| Badge success | #166534 on #dcfce7 | 6.49 |
| Badge warning | #854d0e on #fef3c7 | 6.15 |
| Badge danger | #991b1b on #fee2e2 | 6.80 |
| Badge info | #1e40af on #dbeafe | 7.15 |
| Badge accent | #5b21b6 on #ede9fe | 7.57 |
| Badge neutral | #374151 on #e5e7eb | 8.33 |
| Message success | #14532d on #f0fdf4 | 8.70 |
| Message error, error box | #7f1d1d on #fef2f2 | 9.16 |
| Message info | #1e3a8a on #eff6ff | 9.52 |
| Message warning | #78350f on #fffbeb | 8.75 |
| Field error / surface | #b91c1c on #ffffff | 6.47 |
| Field error / error background | #b91c1c on #fef2f2 | 5.91 |
| Table header | #1e1b2e on #eceef8 | 14.50 |
| Tiles: Offers, Stock, Search | #4338ca, #0f766e, #1d4ed8 on #ffffff | 7.90, 5.47, 6.70 |
| Tiles: Redistributions, Statistics | #6d28d9, #b45309 on #ffffff | 7.10, 5.02 |
| Tiles: Notifications, Administration | #be123c, #475569 on #ffffff | 6.29, 7.58 |
| Unread notice | #be123c on #fff7f9 | 5.96 |
| Input border (non-text) | #767b96 on #ffffff | 4.16 |
| Focus ring (non-text) | #4338ca on #ffffff; #a5b4fc on #1e1b4b | 7.90; 8.02 |

Status tones: offers IN_PROGRESS info, AWAITING_CONFIRMATION warning, CONFIRMED accent (awaiting delivery),
RECEIVED success, REFUSED danger, EXPIRED neutral; items IN_STOCK success, RESERVED warning, AT_CONSIGNMENT
accent, LEFT neutral; confirmations PENDING warning, CONFIRMED success, REFUSED danger, EXPIRED and CANCELLED
neutral; redistributions AWAITING_CONFIRMATION warning, DONE success, EXPIRED neutral, CANCELLED danger.

**Readings used (to check)**
- "Confirm" and "Refuse" on the public page are the existing "I confirm" / "I refuse" (tests check
  `I confirm<`); only their size and colour changed.
- The counts "already available" are the ones the existing services give without a new method.
- A chart per table shows the table's first figure column ("Received" for the categories); tables whose
  second column is not a whole number (amounts, rates) get no chart.
- "Mark all as read" is hidden when there is no notice (it had nothing to do).

**Not done on purpose:** no change to the PDF documents (they have their own layout); no dark mode; the
Django debug pages (404 with `DEBUG=1`) keep Django's look, `404.html` is used in production.

**Open questions**
1. Public page: keep "I confirm" / "I refuse", or shorten to "Confirm" / "Refuse" (tests and Gherkin wording to
   change together)?
2. Statistics charts: is the first figure column the right one for each table (e.g. "Accepted" or the
   acceptance rate for the categories instead of "Received")?
3. Home count of the stock: `StockService.stock_by_place` loads every item present to count them. Fine at the
   association's size; add a count method to the service if the stock grows to thousands of items?
4. Long tables scroll inside their frame (75 % of the screen) so that the header stays visible: acceptable, or
   should the whole page scroll instead (the header then scrolls away)?
5. `lines.js` is the only script (new offer). Keep it, or show all five rows always as before?
6. Colours: indigo and violet as the brand colours, chosen here. Does the association have its own colours or a
   logo to use instead of the heart icon?

**Result:** `pytest -q`: 1311 passed (125 new), 97 % coverage; `ruff check .` and `ruff format --check .`: clean;
`check --deploy --fail-level WARNING` with production variables: no issues. Every page opened at 1280 px and
375 px in Chromium: no horizontal overflow, one `<h1>`, no inline style; the menu opens on the small screen
without script; the first Tab reaches "Skip to the content". Weight of the heaviest page checked (new offer):
about 47 KB (HTML 14 KB, CSS 32 KB, JS 1.3 KB).
