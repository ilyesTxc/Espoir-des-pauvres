# Gherkin traceability

Validation of every scenario of `docs/specifications.md` ("Acceptance criteria (Gherkin)"), step 5 of the work
plan of the README. Tests in `Backend/tests/`; run with `pytest -q -rxX` in `Backend/`.

Updated in Step 15b (interface in English) and Step 15c (direct gift scenario corrected): every scenario
passes. See "Decisions" below.

## Summary

| | Scenarios |
| --- | --- |
| Total (4 features) | **13** |
| Pass | **13** |
| Fail (marked `xfail`) | **0** |
| Not testable | **0** |

## Decisions

1. **Carriers also confirm a direct gift (2026-11-29, Step 15c).** In Step 15 the scenario "Direct gift confirmed
   by the beneficiary" failed: after the beneficiary's confirmation the item stayed RESERVED, because a direct
   gift with transport data also waits for each carrier's confirmation (Step 8). The specification disagreed
   with itself: F2.12 lists the carriers among the parties who confirm a redistribution and US09 says carriers
   confirm each delivery. The team decided that the carriers confirm too, as in F2.12 and US09: the code was
   right and is not changed. The scenario of `docs/specifications.md` was rewritten (and renamed "Direct gift
   confirmed by the beneficiary and the carrier", with a "Corrected on 2026-11-29" note): the beneficiary
   confirms and the redistribution stays awaiting confirmation; the carrier confirms, then the item leaves the
   stock. The test follows the new text and its `xfail` mark was removed.
2. **The whole interface is in English (Step 15b).** In Step 15 the scenario "No result" failed because the page
   showed the French message "Aucun objet trouvé." while the scenario asks for "No item found". The team
   decided that every text shown to a user is in English, as the Gherkin: pages, menus, buttons, forms, flash
   messages, the confirmation page, PDF documents, statistics, page addresses; `LANGUAGE_CODE = "en"` and
   English emails by default. The page now shows "No item found" exactly and the `xfail` mark was removed (see
   `docs/ai-notes/step-15b-english-ui.md`).

## Scenarios

| Feature | Scenario | User story | Test file | Test name | Result |
| --- | --- | --- | --- | --- | --- |
| Log in | Successful login | US01, US02 | `test_gherkin_login.py` | `test_scenario_successful_login` | passe |
| Log in | Wrong password | US01, US02 | `test_gherkin_login.py` | `test_scenario_wrong_password` | passe |
| Log in | Session expired | US01, US02 | `test_gherkin_login.py` | `test_scenario_session_expired` | passe |
| Double verification of an accepted offer | The member accepts, the donor has not confirmed yet | US06, US07, US08, US10 | `test_gherkin_double_verification.py` | `test_scenario_the_member_accepts_the_donor_has_not_confirmed_yet` | passe |
| Double verification of an accepted offer | All parties confirm, then the items are delivered | US06, US07, US08, US10 | `test_gherkin_double_verification.py` | `test_scenario_all_parties_confirm_the_offer_becomes_a_confirmed_order` and `test_scenario_all_parties_confirm_then_the_carrier_confirms_the_delivery` | passe |
| Double verification of an accepted offer | The donor refuses | US06, US07, US08, US10 | `test_gherkin_double_verification.py` | `test_scenario_the_donor_refuses` | passe |
| Double verification of an accepted offer | Nobody confirms within 7 days | US06, US07, US08, US10 | `test_gherkin_double_verification.py` | `test_scenario_nobody_confirms_within_7_days` | passe |
| Double verification of an accepted offer | Expired link | US06, US07, US08, US10 | `test_gherkin_double_verification.py` | `test_scenario_expired_link` | passe |
| Double verification of an accepted offer | Incomplete acceptance details | US06, US07, US08, US10 | `test_gherkin_double_verification.py` | `test_scenario_incomplete_acceptance_details_without_any_carrier` (and `..._with_nothing_entered`) | passe |
| Redistribute an item | Direct gift confirmed by the beneficiary and the carrier (corrected 2026-11-29) | US15, US16, US09 | `test_gherkin_redistribution.py` | `test_scenario_direct_gift_confirmed_by_the_beneficiary_and_the_carrier` | passe (since Step 15c, decision 1) |
| Redistribute an item | Item no longer in stock | US15, US16 | `test_gherkin_redistribution.py` | `test_scenario_item_no_longer_in_stock` | passe |
| Search the stock | Search by property | US21 | `test_gherkin_search.py` | `test_scenario_search_by_property` | passe |
| Search the stock | No result | US21 | `test_gherkin_search.py` | `test_scenario_no_result` | passe (since Step 15b, decision 2) |

## How the scenarios are tested

- **Text:** every Given/When/Then line of the specification is written, word for word, as a comment above the
  code that checks it (checked automatically: the 82 Gherkin lines of the specification, the Step 15c correction note included, all appear in the tests).
- **Web or service:** the two features of Step 15 (redistribution, search) go through the web pages with the
  Django test client over HTTPS, as in production; the beneficiary answers on the public page of the link. The
  features "Log in" and "Double verification" were tested in Step 5 through the services, before the web pages
  existed; their screen steps are also covered by the web tests of Steps 9 and 10:

  | Step of the scenario | Web test |
  | --- | --- |
  | Successful login: "the main menu is displayed" | `test_step09_web_base.py::test_a_successful_login_opens_the_home_page_with_the_menu` |
  | Wrong password: the message is shown | `test_step09_web_base.py::test_a_wrong_password_shows_the_message_and_opens_no_session` |
  | Session expired: "the login page is displayed" | `test_step09_web_base.py::test_the_session_ends_after_one_hour_without_activity` |
  | Expired link: "This link has expired" is shown | `test_step09_web_base.py::test_an_expired_link_shows_the_message_and_records_nothing` |
  | Incomplete acceptance details: "the missing fields are highlighted" | `test_step10_web_pages.py::test_missing_acceptance_details_are_highlighted_and_nothing_is_kept` |

- **Statistics:** "Nobody confirms within 7 days ... it is still counted in the statistics" now checks the real
  statistics (`StatisticsService.offers_received`: 1 received, 1 expired); in Step 5 it could only check that
  the offer was kept in the database.
- **Readings used** (no scenario is changed or added):
  - A quoted **message** must be shown exactly as written. A quoted **state** is a state, whatever language the
    page names it in: the specification itself names states in French ("En attente de confirmation") and in
    English ("Expired", "awaiting confirmation"). Since Step 15b the pages name every state in English: "the item
    is shown as 'awaiting confirmation'" is met by the page showing "Awaiting confirmation" (the item is
    RESERVED); "En cours de traitement", "En attente de confirmation" and "Oui" of the feature "Double
    verification" are shown as "In progress", "Awaiting confirmation" and "Yes" (that feature is checked on the
    stored states, so its tests did not change).
  - "1.2 m wide": the property `width` with the value 1.2 (metres); "width greater than 1 m": `width > 1`.
  - "under 2 seconds": the time of the search request, on the test data, checked by a separate test marked
    `perf` (`pytest -m perf`, not in the default run). It is not a load test on the real stock.
- **Failures are not fixed in the validation step:** a failing scenario is marked `pytest.mark.xfail(strict=True,
  raises=AssertionError, reason=...)` until the team decides. `strict=True` makes the test fail the day the
  scenario passes, so the mark is then removed; `raises=AssertionError` makes sure no other error hides behind
  the expected failure. Since Step 15c no test carries this mark (both decisions are taken, see "Decisions").
