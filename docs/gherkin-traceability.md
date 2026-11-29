# Gherkin traceability

Validation of every scenario of `docs/specifications.md` ("Acceptance criteria (Gherkin)"), step 5 of the work
plan of the README. Tests in `Backend/tests/`; run with `pytest -q -rxX` in `Backend/`.

Updated in Step 15b: the whole interface is now in English (team decision), so "No result" passes.

## Summary

| | Scenarios |
| --- | --- |
| Total (4 features) | **13** |
| Pass | **12** |
| Fail (marked `xfail`, the application code is not changed) | **1** |
| Not testable | **0** |

The failure:

1. **Redistribute an item / Direct gift confirmed by the beneficiary.** After the beneficiary confirms through the
   link, the item stays RESERVED: a direct gift with transport data also waits for each carrier's confirmation
   (Step 8). The specification disagrees with itself: F2.12 lists the carriers among the parties who confirm a
   redistribution and US09 says carriers confirm each delivery, while this scenario says the beneficiary's
   confirmation is enough. Checked in the data: after the beneficiary's answer the redistribution is still
   AWAITING_CONFIRMATION, the beneficiary's link CONFIRMED and the carrier's link PENDING. **Decision needed:**
   do the carriers of a direct gift confirm (then the scenario must say so), or only the beneficiary (then the
   code must change)?

Fixed in Step 15b: **Search the stock / No result** failed in Step 15 because the page showed the French
message "Aucun objet trouvé."; the team decided that the whole interface is in English, the page now shows
"No item found" exactly, and the `xfail` mark was removed.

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
| Redistribute an item | Direct gift confirmed by the beneficiary | US15, US16 | `test_gherkin_redistribution.py` | `test_scenario_direct_gift_confirmed_by_the_beneficiary` | **échoue** (xfail, see 1 above) |
| Redistribute an item | Item no longer in stock | US15, US16 | `test_gherkin_redistribution.py` | `test_scenario_item_no_longer_in_stock` | passe |
| Search the stock | Search by property | US21 | `test_gherkin_search.py` | `test_scenario_search_by_property` | passe |
| Search the stock | No result | US21 | `test_gherkin_search.py` | `test_scenario_no_result` | passe (since Step 15b) |

## How the scenarios are tested

- **Text:** every Given/When/Then line of the specification is written, word for word, as a comment above the
  code that checks it (checked automatically: the 77 Gherkin lines of the specification all appear in the tests).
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
  - "under 2 seconds": the time of the search request in the test, on the test data. It is not a load test on
    the real stock.
- **Failures are not fixed here:** a failing scenario is marked `pytest.mark.xfail(strict=True,
  raises=AssertionError, reason=...)`. `strict=True` makes the test fail the day the scenario passes, so the mark
  is then removed; `raises=AssertionError` makes sure no other error hides behind the expected failure.
