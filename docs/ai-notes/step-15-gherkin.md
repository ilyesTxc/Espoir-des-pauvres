# Step 15: validation against the Gherkin scenarios

**Asked:** step 5 of the work plan: validate every Gherkin scenario of `docs/specifications.md`. List the
features and scenarios; a `tests/test_gherkin_*.py` file for each feature that had none, one test per scenario
with its Given/When/Then text as comments (style of `test_gherkin_double_verification.py`), through the Django
test client when the scenario goes through the web pages; invent no scenario; a failing scenario is not fixed but
marked `xfail` with its reason; `docs/gherkin-traceability.md`.

**Features and scenarios of the specification** (4 features, 13 scenarios)
- Log in (US01, US02): Successful login; Wrong password; Session expired.
- Double verification of an accepted offer (US06, US07, US08, US10): The member accepts, the donor has not
  confirmed yet; All parties confirm, then the items are delivered; The donor refuses; Nobody confirms within
  7 days; Expired link; Incomplete acceptance details.
- Redistribute an item (US15, US16): Direct gift confirmed by the beneficiary; Item no longer in stock.
- Search the stock (US21): Search by property; No result.

**Done**
- Checked first that the two existing files (written in Step 5 from a copy of the Notion page) match the
  specification: all their Gherkin lines appear word for word.
- New `tests/test_gherkin_redistribution.py` and `tests/test_gherkin_search.py` (web pages, HTTPS client, the
  beneficiary on the public link page). The tests were first run without any mark, to see the real results.
- `test_gherkin_double_verification.py`: "it is still counted in the statistics" now checks
  `StatisticsService` (it existed since Step 12); before, the test could only check that the offer was kept.
- `docs/gherkin-traceability.md`: summary and the table Feature / Scenario / user story / file / test / result.

**Result: 11 scenarios pass, 2 fail (xfail), 0 not testable.**
1. *Direct gift confirmed by the beneficiary* fails: with transport data the gift also waits for the carrier's
   confirmation (Step 8), so the item stays RESERVED after the beneficiary's confirmation. Checked in the data:
   beneficiary CONFIRMED, carrier PENDING, redistribution AWAITING_CONFIRMATION. The specification is
   inconsistent: F2.12 and US09 make the carriers confirm, the scenario does not.
2. *No result* fails: the page shows "Aucun objet trouvé." and the scenario asks for "No item found".
Both are marked `xfail(strict=True, raises=AssertionError)`: the test turns red the day the scenario passes,
and no other error can hide behind the expected one.

**Readings used (to check)**
- A quoted message must appear exactly; a quoted state is checked by its meaning (the specification names states
  in French and in English: "En attente de confirmation", "Expired", "awaiting confirmation").
- "1.2 m wide" is the property `width` = 1.2 (metres); "under 2 seconds" is the time of the request in the test,
  on test data, not a load test.
- The scenarios "Log in" and "Double verification" stay tested through the services (Step 5); their screen steps
  are covered by web tests of Steps 9 and 10, listed in the traceability file.

**Not done on purpose:** no application code was changed (the two failures need a decision first).

**Open questions**
1. Direct gift: do the carriers confirm too (current code; then the scenario should say so), or only the
   beneficiary (then `DirectGift` must stop asking the carriers)?
2. Language of the interface: show "No item found" (English, as the other messages of the Gherkin), or write the
   Gherkin in French? Same question as Step 9, question 1.
3. "Under 2 seconds": should a test on a realistic volume of items be added (e.g. 10 000 items), since the
   property filter runs in Python (Step 7, question 4)?
4. `docs/specifications.md` is not committed yet (it appears as a new file). Commit it with this step?

**Result:** ruff, ruff format and `makemigrations --check` clean; 908 tests green, 2 skipped (the concurrency
tests, SQLite; they run in the MySQL CI job), 2 xfailed (the two scenarios above).

**Decisions after Step 15**
- Step 15b (interface language): the whole interface is in English, as the Gherkin. "No result" passes (the page
  shows "No item found"); its `xfail` was removed. See `step-15b-english-ui.md`.
- Step 15c, 2026-11-29 (open question 1): carriers also confirm a direct gift, as in F2.12 and US09. The code is
  right and was not changed. The scenario of `docs/specifications.md` was rewritten as "Direct gift confirmed by
  the beneficiary and the carrier", with a note "Corrected on 2026-11-29 (team decision)": the beneficiary
  confirms and the redistribution stays awaiting confirmation, then the carrier confirms and the item leaves the
  stock. `test_gherkin_redistribution.py` follows the new text (Given/When/Then as comments) and its `xfail` was
  removed. Now 13 scenarios out of 13 pass, 0 xfailed.
