"""Feature: Search the stock (US21) - the scenarios of docs/specifications.md.

One test per scenario, with its Given/When/Then steps as comments. The member searches through the
web page (Django test client over HTTPS, as in production). A scenario the application does not meet
is marked xfail with the reason (the code is not changed in Step 15): see
docs/gherkin-traceability.md.
"""

import time

import pytest
from django.urls import reverse

from app.enums import ItemStatus
from tests.factories import (
    CategoryFactory,
    ConsignmentShopFactory,
    ItemFactory,
    MemberFactory,
    StorageLocationFactory,
)
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def browser():
    """The logged-in member's browser."""
    client = HttpsClient()
    client.force_login(MemberFactory(username="sami"))
    return client


def search(browser, **criteria):
    """Send the search form of the page (three property rows, as the page shows them)."""
    data = {"category": "", "keywords": "", "p-TOTAL_FORMS": "3", "p-INITIAL_FORMS": "0"}
    data.update(criteria)
    return browser.get(reverse("search"), data)


# Scenario: Search by property
def test_scenario_search_by_property(browser):
    tables = CategoryFactory(name="Tables")
    # Given the stock contains table "T1" 1.2 m wide in the garde-meuble
    t1 = ItemFactory(
        category=tables,
        description="table T1",
        properties={"width": 1.2},
        current_location=StorageLocationFactory(name="Garde-meuble Nord"),
    )
    # And table "T2" 0.8 m wide in a dépôt-vente
    t2 = ItemFactory(
        category=tables,
        description="table T2",
        properties={"width": 0.8},
        current_location=ConsignmentShopFactory(name="Dépôt-vente Medina"),
        status=ItemStatus.AT_CONSIGNMENT,
    )
    # And table "T3" 1.5 m wide that has already been redistributed
    t3 = ItemFactory(
        category=tables, description="table T3", properties={"width": 1.5}, status=ItemStatus.LEFT
    )
    # When the member searches category "Tables" with width greater than 1 m
    started = time.perf_counter()
    response = search(
        browser, category=tables.pk, **{"p-0-name": "width", "p-0-operator": ">", "p-0-value": "1"}
    )
    elapsed = time.perf_counter() - started
    # Then only "T1" is listed with its reference and location
    assert [item.reference for item in response.context["results"]] == [t1.reference]
    shown = response.content.decode()
    assert t1.reference in shown
    assert "Garde-meuble Nord" in shown
    assert t2.reference not in shown
    assert t3.reference not in shown
    # And the result is shown in under 2 seconds
    assert elapsed < 2


# Scenario: No result
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        'The page shows the French message "Aucun objet trouvé." while the scenario asks for '
        '"No item found" (the language of the interface is an open question of Step 9).'
    ),
)
def test_scenario_no_result(browser):
    # When the member searches the keyword "piano"
    response = search(browser, keywords="piano")
    assert response.context["results"] == []  # the search finds nothing
    # Then the message "No item found" is shown
    assert "No item found" in response.content.decode(), "the page shows another message"
