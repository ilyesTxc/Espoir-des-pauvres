# Step 10: the business pages

**Asked:** the pages of the modules, following the structure of the paper sheets: offers (list to process, new
offer with its lines, accept or refuse), stock (by place, item sheet with history, change of place, take back
from a dépôt-vente), search (category, keywords, properties through `SearchService`), redistributions (the four
kinds, follow their state), administration (accounts, administrators only). Same style as Step 9, no business
rule in the views. `docs/specifications.md` does not exist; **the paper sheets are not in the repository** (see
question 1).

**Pages** (all need a logged-in member; every action is a POST with a CSRF token; GET on an action: 405)
- Offers: `/offres/` (offers to process: reference, date, donor, status); `/offres/nouvelle/` (donor block, a
  table of 5 line rows: category, nature, quantity, description, properties written "nom : valeur"; empty rows
  ignored; transport needed or not); `/offres/<ref>/` (the offer, its lines, "add a line" while in progress, the
  decision Oui / Non / En cours with the acceptance details: date, planned garde-meuble, transport date, carriers,
  vehicles; the state of each confirmation; "confirm the receipt" for an offer without transport; the items once
  in stock). Missing acceptance details are highlighted on their fields (sequence 1).
- Stock: `/stock/` (every place with its items still present); `/stock/objets/<ref>/` (the item, its properties,
  its offer, its full history with who did what; "change place" for an item in stock; "take back" for an item at a
  dépôt-vente; "redistribute" for an item in stock).
- Search: `/recherche/`, a GET form (category, keywords, three property rows name / operator / value); results
  with place and state; "Aucun objet trouvé"; an address with only `?keywords=` works too.
- Redistributions: `/redistributions/` (all of them, waiting ones first, with destination and state);
  `/redistributions/nouvelle/<ref>/` (choose the destination, then its form: garde-meuble, bi-annual sale,
  dépôt-vente, direct gift with an optional transport); `/redistributions/<n>/` (its data, the answers with the
  refusal reason, the sale of a deposit).
- Administration: `/administration/` (accounts with role and state, deactivate / reactivate, new account).
- The menu gets "Redistributions"; Statistics stays a placeholder (a later step).

**How the views stay without rules:** forms only read and type the input (`app/forms.py`); fields are optional
in the forms so that the services decide what is required, and `app/views/errors.py` puts their errors back on
the fields. Labels of the stored values are translated for display only (`app/templatetags/labels.py`).
Several service calls that must succeed together run in one transaction (a transport planned for a refused
acceptance or redistribution is undone).

**Additions to the services (to check)**
- `TransportService.plan(date, carriers, vehicles)` (new service, not in the reference): the pages create the
  transport they pass to `OfferService.decide` or `RedistributionService.record`.
- `OfferService.add_line(member, reference, line)`; `RedistributionService.get`, `to_follow`, `destination`;
  `AuthService.members(actor)` (administrators only).
- `AuthService.create_member` now refuses a taken username with a `ValidationError` on `username` (it raised a
  database `IntegrityError`); the Step 2 test was changed accordingly.
- A number typed in a form ("120", "1.5") is stored as a number, so that the search compares it (question 5 of
  Step 7, decided in the form, `TODO(question)` in `app/forms.py`).
- Planned storage place and "change place" list the garde-meubles only (a dépôt-vente is reached by a deposit).

**Tests:** `tests/test_step10_web_pages.py` (95 tests): access and POST-only actions, CSRF, each page and each
action through the service, the service errors shown on the right field, nothing kept when something fails.

**Not done on purpose:** pages for the reference data (categories, places, carriers, vehicles, beneficiaries,
requesters, dépôts-ventes: see question 2); statistics and PDF sheets; the notification panel page; carrier
delivery and shop sale on the public link page.

**Open questions**
1. The paper sheets: can they be added to the repository (scan or photo)? The forms follow the activity diagrams
   and the models in that order (`TODO(question)` in `app/forms.py`).
2. Reference data (categories, places, carriers, vehicles, beneficiaries, requesters, dépôts-ventes) can only be
   created from the Django shell today. Pages for them, for which role?
3. A decimal comma in a property ("1,5") stays text and is not compared as a number. Read it as 1.5?
4. Can an administrator deactivate their own account from the page? The service allows it (question 3 of Step 2).
5. Should the offers list also show refused, expired and received offers (an archive), with a filter?

**Result:** ruff, ruff format, bandit and `makemigrations --check` clean; `check --deploy --fail-level WARNING`
with production variables: no issues; 784 tests green + 2 skipped (the two concurrency tests, SQLite).
