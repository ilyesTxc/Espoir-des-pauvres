"""Feature: Double verification of an accepted offer (US06, US07, US08, US10).

The scenarios of the specification sheet (Notion), one test each, with the Given/When/Then steps
as comments. They run through OfferService and ConfirmationService, as the web layer will.
Steps that belong to a later step of the plan are kept as skipped tests so they stay visible.

  Background:
    Given a logged-in member
    And an offer "O-2026-015" with status "En cours de traitement"
"""

import re

import pytest
from freezegun import freeze_time

from app.enums import (
    ConfirmationStatus,
    HistoryEventType,
    ItemStatus,
    NotificationKind,
    OfferDecision,
    OfferStatus,
    PartyType,
)
from app.exceptions import IncompleteOffer, LinkExpired
from app.models import Confirmation, Item, Notification, Offer
from app.services import ConfirmationService, OfferService, StatisticsService
from tests.factories import (
    CategoryFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    StorageLocationFactory,
    TransportFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db

offers = OfferService()
links = ConfirmationService()


@pytest.fixture
def member():
    """Given a logged-in member."""
    return MemberFactory(email="member@example.tn")


def an_offer_in_progress(member, *, carriers=2):
    """And an offer with status "En cours de traitement" (here: 4 kitchen chairs, complete)."""
    offer = complete_offer(carriers=carriers, created_by=member)
    offer.lines.all().delete()
    OfferLineFactory(offer=offer, category=CategoryFactory(), nature="kitchen chair", quantity=4)
    assert offer.status == OfferStatus.IN_PROGRESS
    assert re.fullmatch(r"O-\d{4}-\d{3}", offer.reference)  # "O-2026-015"
    return offer


def parties(offer):
    return list(Offer.objects.get(pk=offer.pk).current_confirmations().order_by("pk"))


def status(offer):
    return Offer.objects.get(pk=offer.pk).status


# Scenario: The member accepts, the donor has not confirmed yet
def test_scenario_the_member_accepts_the_donor_has_not_confirmed_yet(member, gateway):
    offer = an_offer_in_progress(member)
    # When the member sets acceptance to "Oui" and enters complete acceptance details
    offers.decide(member, offer.pk, OfferDecision.ACCEPT)
    # Then the offer status becomes "En attente de confirmation"
    assert status(offer) == OfferStatus.AWAITING_CONFIRMATION
    # And a confirmation link is sent to the donor and to each carrier
    assert [c.party_type for c in parties(offer)] == [
        PartyType.DONOR,
        PartyType.CARRIER,
        PartyType.CARRIER,
    ]
    sent_to = {to for to, _, _ in gateway.sent}
    assert sent_to == {c.contact for c in parties(offer)}
    for c in parties(offer):
        assert c.link in next(body for to, _, body in gateway.sent if to == c.contact)
    # And the item is not in the stock yet
    assert Item.objects.count() == 0


# Scenario: All parties confirm, then the items are delivered
def test_scenario_all_parties_confirm_the_offer_becomes_a_confirmed_order(member):
    # Given the offer "O-2026-015" with one line "4 kitchen chairs" is "En attente de confirmation"
    offer = an_offer_in_progress(member)
    offers.decide(member, offer.pk, OfferDecision.ACCEPT)
    assert offer.lines.get().quantity == 4
    # When the donor and every carrier confirm through their links
    for conf in parties(offer):
        assert status(offer) == OfferStatus.AWAITING_CONFIRMATION
        links.confirm(conf.token)
    # Then the offer becomes a confirmed order
    assert status(offer) == OfferStatus.CONFIRMED
    assert Notification.objects.filter(
        recipient=member, kind=NotificationKind.ORDER_CONFIRMED
    ).exists()
    # And no item is in the stock yet
    assert Item.objects.count() == 0


# Scenario: All parties confirm, then the items are delivered (second part)
def test_scenario_all_parties_confirm_then_the_carrier_confirms_the_delivery(member):
    # Given the offer with one line "4 kitchen chairs" is "En attente de confirmation"
    offer = an_offer_in_progress(member, carriers=1)
    with freeze_time("2026-03-02 09:00:00"):
        offers.decide(member, offer.pk, OfferDecision.ACCEPT)
    donor, carrier = parties(offer)
    # When the donor and every carrier confirm through their links
    with freeze_time("2026-03-03 10:00:00"):
        links.confirm(donor.token)
    with freeze_time("2026-03-04 14:30:00"):
        links.confirm(carrier.token)
    # Then the offer becomes a confirmed order, and no item is in the stock yet
    assert status(offer) == OfferStatus.CONFIRMED
    assert Item.objects.count() == 0
    # When the carrier confirms the delivery to the garde-meuble
    with freeze_time("2026-03-05 08:00:00"):
        items = links.confirm_delivery(carrier.token)
    # Then 4 items are created in the stock, each with its own unique reference
    assert len(items) == 4
    assert Item.objects.filter(status=ItemStatus.IN_STOCK).count() == 4
    assert len({i.reference for i in items}) == 4
    assert {i.current_location for i in items} == {offer.planned_location}
    # And each confirmation is recorded in the history with its date and time
    for item in items:
        confirmations = item.history().filter(event_type=HistoryEventType.CONFIRMATION)
        assert [(e.confirmation, e.date_time.isoformat()[:16]) for e in confirmations] == [
            (donor, "2026-03-03T10:00"),
            (carrier, "2026-03-04T14:30"),
        ]
    assert status(offer) == OfferStatus.RECEIVED


# Scenario: The donor refuses
def test_scenario_the_donor_refuses(member):
    # Given the offer "O-2026-015" is "En attente de confirmation"
    offer = an_offer_in_progress(member)
    offers.decide(member, offer.pk, OfferDecision.ACCEPT)
    donor = parties(offer)[0]
    assert donor.party_type == PartyType.DONOR
    # When the donor refuses through the link
    links.refuse(donor.token, "We changed our mind")
    # Then the offer goes back to "En cours de traitement"
    assert status(offer) == OfferStatus.IN_PROGRESS
    # And the member sees that the donor refused
    notice = Notification.objects.get(recipient=member, kind=NotificationKind.REFUSAL)
    assert offer.donor.name in notice.message
    assert "refused" in notice.message
    assert "We changed our mind" in notice.message


# Scenario: Nobody confirms within 7 days
def test_scenario_nobody_confirms_within_7_days(member):
    # Given the offer "O-2026-015" has been "En attente de confirmation" for 7 days
    with freeze_time("2026-03-02 09:00:00"):
        offer = an_offer_in_progress(member)
        offers.decide(member, offer.pk, OfferDecision.ACCEPT)
        assert offer in offers.offers_to_process()
    # And the donor has not confirmed
    assert all(c.status == ConfirmationStatus.PENDING for c in parties(offer))
    # When the daily check runs
    with freeze_time("2026-03-09 09:00:00"):
        links.check_expired()
        # Then the offer status becomes "Expired"
        assert status(offer) == OfferStatus.EXPIRED
        # And the offer no longer appears in the list of offers to process
        assert offer not in offers.offers_to_process()
        # And it is still counted in the statistics (kept in the database)
        assert Offer.objects.filter(status=OfferStatus.EXPIRED).count() == 1
        figures = StatisticsService().offers_received(2026)  # Step 12: the real statistics
        assert (figures["received"], figures["expired"]) == (1, 1)


# Scenario: Expired link
def test_scenario_expired_link(member):
    # Given a confirmation link sent more than 7 days ago
    with freeze_time("2026-03-02 09:00:00"):
        offer = an_offer_in_progress(member)
        offers.decide(member, offer.pk, OfferDecision.ACCEPT)
        donor = parties(offer)[0]
    # When the donor opens the link
    with freeze_time("2026-03-10 09:00:00"):
        with pytest.raises(LinkExpired) as error:
            links.load(donor.token)
        # Then the message "This link has expired" is shown
        assert str(error.value) == "This link has expired"
        # And no confirmation is recorded
        with pytest.raises(LinkExpired):
            links.confirm(donor.token)
    saved = Confirmation.objects.get(pk=donor.pk)
    assert saved.status != ConfirmationStatus.CONFIRMED
    assert saved.answered_at is None
    assert status(offer) == OfferStatus.AWAITING_CONFIRMATION


# Scenario: Incomplete acceptance details
def test_scenario_incomplete_acceptance_details_without_any_carrier(member, gateway):
    offer = OfferFactory(created_by=member)
    OfferLineFactory(offer=offer)
    transport = TransportFactory()  # a transport, but no carrier
    # When the member sets acceptance to "Oui" without any carrier
    with pytest.raises(IncompleteOffer) as error:
        offers.decide(
            member,
            offer.pk,
            OfferDecision.ACCEPT,
            {"planned_location": StorageLocationFactory(), "transport": transport},
        )
    # Then the missing fields are highlighted
    assert error.value.missing == ["carriers"]
    # And the offer stays "En cours de traitement"
    assert status(offer) == OfferStatus.IN_PROGRESS
    assert gateway.sent == []


def test_scenario_incomplete_acceptance_details_with_nothing_entered(member):
    offer = OfferFactory(created_by=member)
    with pytest.raises(IncompleteOffer) as error:
        offers.decide(member, offer.pk, OfferDecision.ACCEPT)
    assert error.value.missing == ["lines", "planned_location", "transport"]
    assert status(offer) == OfferStatus.IN_PROGRESS


# The list of offers to process (used by the scenarios above)
def test_the_list_of_offers_to_process(member):
    in_progress = complete_offer()
    waiting = complete_offer()
    offers.decide(member, waiting.pk, OfferDecision.ACCEPT)
    confirmed = complete_offer(transport_needed=False)
    offers.decide(member, confirmed.pk, OfferDecision.ACCEPT)
    for conf in parties(confirmed):
        links.confirm(conf.token)
    refused = complete_offer()
    offers.decide(member, refused.pk, OfferDecision.REFUSE)
    expired = complete_offer()
    with freeze_time("2026-03-02 09:00:00"):
        offers.decide(member, expired.pk, OfferDecision.ACCEPT)
    with freeze_time("2026-03-10 09:00:00"):
        links.check_expired()
    listed = set(offers.offers_to_process())
    assert listed == {in_progress, waiting, confirmed}
    assert Offer.objects.count() == 5  # nothing is deleted, the statistics still see them
