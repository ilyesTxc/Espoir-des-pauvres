# Step 15b: the interface in English

**Asked:** team decision: the whole interface is in English, as the Gherkin scenarios of
`docs/specifications.md`; no French text may stay visible to a user. List the French texts (file:line), translate
them (the exact text of a scenario when it gives one), `LANGUAGE_CODE = "en"` and `NOTIFICATION_LANGUAGE` "en" by
default (`.env.example`), remove the `xfail` of "Search the stock / No result" (not the one of "Direct gift"),
adapt the tests without changing any business rule, update `docs/gherkin-traceability.md`.

**Inventory before the change** (line numbers of the files before Step 15b; every one is translated)
- Templates (`app/templates/`): `403.html` 4-6; `404.html` 4-6; `administration/accounts.html` 5, 8, 13-19,
  28-29, 37, 42-45, 52, 56-62; `administration/restore.html` 2, 5, 7-8, 16-17; `auth/login.html` 2, 5, 18;
  `base.html` 2 (`lang`), 12, 14-19, 25, 30; `confirmation/closed.html` 5, 7; `confirmation/done.html` 5, 7, 9;
  `confirmation/page.html` 6-8, 15, 26, 34; `offers/detail.html` 3, 5, 7, 9-12, 19-25, 29, 32, 36, 38, 52, 57, 62,
  67-68, 77, 91-92, 97; `offers/list.html` 3, 6-7, 12, 26; `offers/new.html` 2, 4, 9-10, 15, 20, 26, 36, 43;
  `pages/home.html` 3-4, 10; `redistributions/choose.html` 2, 4-6, 8-11; `redistributions/detail.html` 8, 13-14,
  16-33, 36, 40, 43, 49; `redistributions/list.html` 6, 10, 25; `redistributions/new.html` 3, 5, 7, 13-14;
  `search/search.html` 3, 5, 10, 22-23, 27, 31, 41 ("Aucun objet trouvé."); `statistics/statistics.html` 2, 5, 9,
  14, 26, 32, 42, 46; `stock/by_place.html` 6-7, 9, 12, 16, 25, 28; `stock/item.html` 3, 7-8, 13-18, 27, 29,
  32-34, 40-43, 48, 51, 57.
- Names of the states, parties, destinations and history events (pages and PDF): `app/labels.py` 8-55.
- Form labels, choices, help texts and errors: `app/forms.py` 56, 71-95, 112-138, 145-172, 207-245, 255-257,
  271-284; login form `app/views/auth.py` 17-18; refusal form `app/views/confirmation.py` 48.
- Flash messages: `app/views/administration.py` 39, 50, 60, 74, 85, 116-117, 143 (date "à"); `app/views/auth.py`
  44; `app/views/offers.py` 21-29, 56, 104, 119; `app/views/pdf.py` 37; `app/views/redistributions.py` 57-58;
  `app/views/stock.py` 45, 52, 67; `app/views/statistics.py` 45.
- Confirmation page by link: `app/views/confirmation.py` 36-40 (party names), 111-127 (summary rows) and the
  templates `confirmation/*.html`.
- Home menu: `app/views/pages.py` 9-13.
- PDF: `app/services/pdf_service.py` 79-511 (titles, headers, facts, "Imprimé le", "Aucun.", transport texts);
  file names in `app/views/pdf.py` 20-65 (`offre-`, `referencement-`, `objets-`, `objet-`, `navette-`) and
  `app/views/statistics.py` 50 (`statistiques-`).
- Statistics page and PDF: `app/services/statistics_service.py` 55-65 (part titles, months), 285-342 (row and
  column names).
- Service errors: already in English (Steps 2 to 8), nothing to translate; the error prefix of
  `app/views/errors.py` 16 lost its French space ("name : message" -> "name: message").
- Emails: `app/messages.py` 8-19 (the French texts). They were already available in English.
- Addresses of the pages (address bar): `config/urls.py` (`/connexion/`, `/offres/`, `/recherche/`,
  `/statistiques/`, `/stock/objets/`, `/administration/comptes/`, `.../sauvegardes/`, ...).
- Django's own texts (field errors such as "This field is required.", `filesizeformat`): French because of
  `LANGUAGE_CODE = "fr"`, English now.

**Done**
- Every text above in English. The Gherkin texts are used exactly: "Invalid username or password", "This link has
  expired", "This item is no longer in stock" (already so), "No item found" (search page, without a final dot,
  as the scenario). States as the specification names them in English: "Expired", "Awaiting confirmation"; the
  history event LEFT is "Departure" ("the departure ... appear in the item history").
- `config/settings.py`: `LANGUAGE_CODE = "en"`, `NOTIFICATION_LANGUAGE` "en" by default; `Backend/.env.example`:
  `NOTIFICATION_LANGUAGE=en`. The French emails stay available only with `NOTIFICATION_LANGUAGE=fr` (the
  setting existed; its tests still pass).
- `<html lang="en">`; the skip link `#contenu` became `#content`.
- Addresses in English (`/login/`, `/logout/`, `/offers/...`, `/stock/items/...`, `/search/`, `/statistics/`,
  `/administration/accounts/...`, `/administration/backups/...`); the route names do not change, so every
  `{% url %}` and `reverse()` follows. `/confirmations/<token>` (already English, written in the sent emails)
  is unchanged.
- PDF file names: `offer-`, `referencing-`, `items-`, `item-`, `shuttle-sheet-`, `statistics-`.
- `tests/test_gherkin_search.py`: `xfail` of "No result" removed; it passes. The `xfail` of "Direct gift" is
  untouched.
- Tests that checked French texts now check the English ones (Steps 9 to 13 and `test_gherkin_redistribution.py`:
  "awaiting confirmation", "Beneficiary Mounir", "Departure"). No test of a rule was removed or weakened. Test
  data stay as they were (categories "Chaises", descriptions "chaise de cuisine", property "largeur": they are
  data entered by members, not texts of the interface).
- `docs/gherkin-traceability.md`: 12 scenarios pass out of 13.

**Readings used (to check)**
- "Garde-meuble" and "dépôt-vente" are kept: the English specification, the Gherkin ("in the garde-meuble",
  "in a dépôt-vente") and the service messages use them as the names of the association's places. The name of the
  association "L'espoir des Pauvres" and the currency "DT" are proper names, also kept.
- Dates stay day/month/year (Tunisia), "à" became "at" ("02/03/2026 at 10:00").
- A quoted value in a message ('Account "leila" created.') is escaped in the HTML (`&quot;`), as every value.

**Not done on purpose:** no business rule changed; the Gherkin of `docs/specifications.md` is not edited.

**Checks (in `Backend/`):** `pytest -q`: 909 passed, 2 skipped (the concurrency tests, SQLite), 1 xfailed
("Direct gift"); `ruff check .` and `ruff format --check .`: clean; `makemigrations --check --dry-run`: no
changes. Grep of common French words (objet, aucun, connexion, enregistrer, confirmer, refuser, retour, offre,
recherche, merci, votre, le/la/les/des...) in `app/templates/`: only "des" in the name "L'espoir des Pauvres".

**Open questions**
1. The feature "Double verification" of the specification still quotes French states and choices ("En cours de
   traitement", "En attente de confirmation", "Oui"), which the pages now show as "In progress", "Awaiting
   confirmation" and "Yes". Update the Gherkin to the English names?
2. "Garde-meuble" and "dépôt-vente": keep them (as the specification) or translate them ("storage unit",
   "consignment shop")?
3. Keep the French emails as an option (`NOTIFICATION_LANGUAGE=fr`), or remove them?
4. The addresses of the pages changed (e.g. `/connexion/` -> `/login/`): fine, or keep the French addresses?
5. Direct gift (unchanged, Step 15 question 1): do the carriers confirm too?
