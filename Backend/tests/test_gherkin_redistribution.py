"""Feature: Redistribute an item (US15, US16) - the scenarios of docs/specifications.md.

One test per scenario, with its Given/When/Then steps as comments. The member works through the
web pages (Django test client over HTTPS, as in production); the beneficiary answers on the public
page of the personal link. A scenario the application does not meet is marked xfail with the reason
(the code is not changed in Step 15): see docs/gherkin-traceability.md.
"""

import pytest
from django.urls import reverse

from app.enums import HistoryEventType, ItemStatus, PartyType, RedistributionDestination
from app.models import Confirmation, HistoryEvent, Item, Redistribution
from tests.factories import (
    BeneficiaryFactory,
    CarrierFactory,
    ItemFactory,
    MemberFactory,
    RequesterFactory,
)
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db


@pytest.fixture
def browser():
    """The logged-in member's browser."""
    client = HttpsClient()
    client.force_login(MemberFactory(username="sami"))
    return client


def page(response) -> str:
    return response.content.decode()


# Scenario: Direct gift confirmed by the beneficiary
@pytest.mark.xfail(
    strict=True,
    raises=AssertionError,
    reason=(
        "With transport data, a direct gift also waits for each carrier's confirmation (Step 8, "
        "F2.12 and US09: carriers confirm each delivery), so after the beneficiary alone confirms "
        "the item stays RESERVED. The scenario says the beneficiary's confirmation is enough."
    ),
)
def test_scenario_direct_gift_confirmed_by_the_beneficiary(browser):
    # Given the item "REF-0042" is in stock
    item = ItemFactory(reference="REF-0042", description="kitchen table")
    assert item.status == ItemStatus.IN_STOCK
    # When the member records a direct gift with requester, beneficiary and transport data
    beneficiary = BeneficiaryFactory(name="Mounir")
    data = {
        "destination": RedistributionDestination.DIRECT_GIFT,
        "requester": RequesterFactory(name="Croissant Rouge").pk,
        "beneficiary": beneficiary.pk,
        "request_date": "2026-03-02",
        "transport_date": "2026-03-03",
        "carriers": [CarrierFactory(name="Transports Ali").pk],
    }
    response = browser.post(reverse("redistribution_new", args=["REF-0042"]), data, follow=True)
    # Then the item is shown as "awaiting confirmation"
    shown = page(response)
    assert "REF-0042" in shown
    assert "En attente de confirmation" in shown  # the state, as the French interface names it
    assert Item.objects.get(pk="REF-0042").status == ItemStatus.RESERVED
    # When the beneficiary confirms receipt through the link
    gift = Redistribution.objects.get().specific()
    link = gift.current_confirmations().get(party_type=PartyType.BENEFICIARY)
    answer = HttpsClient().post(reverse("confirmation", args=[link.token]), {"action": "confirm"})
    assert "Votre confirmation de la commande" in page(answer)
    # Then the item leaves the stock permanently
    assert Item.objects.get(pk="REF-0042").status == ItemStatus.LEFT, (
        "the item is still reserved after the beneficiary's confirmation"
    )
    # And the departure and the confirmation appear in the item history
    kinds = [e.event_type for e in HistoryEvent.objects.filter(item_id="REF-0042")]
    assert HistoryEventType.CONFIRMATION in kinds
    assert HistoryEventType.LEFT in kinds
    sheet = page(browser.get(reverse("item_detail", args=["REF-0042"])))
    assert "Bénéficiaire Mounir" in sheet
    assert "Sortie" in sheet


# Scenario: Item no longer in stock
def test_scenario_item_no_longer_in_stock(browser):
    # Given the item "REF-0042" has already left the association
    ItemFactory(reference="REF-0042", status=ItemStatus.LEFT)
    history_before = HistoryEvent.objects.filter(item_id="REF-0042").count()
    # When the member tries to redistribute it
    url = reverse("redistribution_new", args=["REF-0042"])
    opened = browser.get(url, follow=True)
    sent = browser.post(
        url,
        {
            "destination": RedistributionDestination.DIRECT_GIFT,
            "requester": RequesterFactory().pk,
            "beneficiary": BeneficiaryFactory().pk,
            "request_date": "2026-03-02",
        },
        follow=True,
    )
    # Then the message "This item is no longer in stock" is shown
    assert "This item is no longer in stock" in page(opened)
    assert "This item is no longer in stock" in page(sent)
    # And nothing is recorded
    assert Redistribution.objects.count() == 0
    assert Confirmation.objects.count() == 0
    assert HistoryEvent.objects.filter(item_id="REF-0042").count() == history_before
    assert Item.objects.get(pk="REF-0042").status == ItemStatus.LEFT
