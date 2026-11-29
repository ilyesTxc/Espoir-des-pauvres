"""Feature: Redistribute an item (US15, US16) - the scenarios of docs/specifications.md.

One test per scenario, with its Given/When/Then steps as comments. The member works through the
web pages (Django test client over HTTPS, as in production); the beneficiary answers on the public
page of the personal link. Both scenarios pass (the direct gift scenario was corrected on
2026-11-29, Step 15c): see docs/gherkin-traceability.md.
"""

import pytest
from django.urls import reverse

from app.enums import (
    HistoryEventType,
    ItemStatus,
    PartyType,
    RedistributionDestination,
    RedistributionStatus,
)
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


# Corrected on 2026-11-29 (team decision): carriers also confirm a direct gift, as in F2.12 and US09.  # noqa: E501 (the exact text of the note)
# Scenario: Direct gift confirmed by the beneficiary and the carrier
def test_scenario_direct_gift_confirmed_by_the_beneficiary_and_the_carrier(browser):
    # Given the item "REF-0042" is in stock
    item = ItemFactory(reference="REF-0042", description="kitchen table")
    assert item.status == ItemStatus.IN_STOCK
    # When the member records a direct gift with requester, beneficiary and transport data
    beneficiary = BeneficiaryFactory(name="Mounir")
    carrier = CarrierFactory(name="Transports Ali")
    data = {
        "destination": RedistributionDestination.DIRECT_GIFT,
        "requester": RequesterFactory(name="Croissant Rouge").pk,
        "beneficiary": beneficiary.pk,
        "request_date": "2026-03-02",
        "transport_date": "2026-03-03",
        "carriers": [carrier.pk],
    }
    response = browser.post(reverse("redistribution_new", args=["REF-0042"]), data, follow=True)
    # Then the item is shown as "awaiting confirmation"
    shown = page(response)
    assert "REF-0042" in shown
    assert "awaiting confirmation" in shown.lower()
    assert Item.objects.get(pk="REF-0042").status == ItemStatus.RESERVED
    # And a confirmation link is sent to the beneficiary and to each carrier
    gift = Redistribution.objects.get().specific()
    links = {c.party_type: c for c in gift.current_confirmations()}
    assert set(links) == {PartyType.BENEFICIARY, PartyType.CARRIER}
    assert links[PartyType.CARRIER].party_name == "Transports Ali"
    # When the beneficiary confirms receipt through the link
    answer = HttpsClient().post(
        reverse("confirmation", args=[links[PartyType.BENEFICIARY].token]), {"action": "confirm"}
    )
    assert "Your confirmation of order" in page(answer)
    # Then the redistribution stays "awaiting confirmation"
    gift.refresh_from_db()
    assert gift.status == RedistributionStatus.AWAITING_CONFIRMATION
    detail = page(browser.get(reverse("redistribution_detail", args=[gift.pk])))
    assert "Awaiting confirmation" in detail
    # And the item is still reserved in the stock
    assert Item.objects.get(pk="REF-0042").status == ItemStatus.RESERVED
    assert "REF-0042" in page(browser.get(reverse("stock")))
    # When the carrier confirms the delivery through the link
    answer = HttpsClient().post(
        reverse("confirmation", args=[links[PartyType.CARRIER].token]), {"action": "confirm"}
    )
    assert "Your confirmation of order" in page(answer)
    # Then the item leaves the stock permanently
    assert Item.objects.get(pk="REF-0042").status == ItemStatus.LEFT
    gift.refresh_from_db()
    assert gift.status == RedistributionStatus.DONE
    assert "REF-0042" not in page(browser.get(reverse("stock")))
    # And the departure and both confirmations appear in the item history
    kinds = [e.event_type for e in HistoryEvent.objects.filter(item_id="REF-0042")]
    assert kinds.count(HistoryEventType.CONFIRMATION) == 2
    assert HistoryEventType.LEFT in kinds
    sheet = page(browser.get(reverse("item_detail", args=["REF-0042"])))
    assert "Beneficiary Mounir" in sheet
    assert "Carrier Transports Ali" in sheet
    assert "Departure" in sheet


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
