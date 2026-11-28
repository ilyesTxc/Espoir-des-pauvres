"""Database behaviour: order table, confirmation foreign key, injectable clock."""

import datetime as dt

import pytest
from freezegun import freeze_time

from app import clock
from app.enums import ConfirmationStatus, LocationKind, PartyType
from app.models import (
    Beneficiary,
    Category,
    Confirmation,
    Donor,
    GardeMeubleDeparture,
    HistoryEvent,
    Item,
    Member,
    Offer,
    OfferLine,
    Order,
    StorageLocation,
)

pytestmark = pytest.mark.django_db


@pytest.fixture
def member():
    return Member.objects.create(username="m", password_hash="x", full_name="M")


def test_confirmation_points_to_any_order(member):
    donor = Donor.objects.create(name="D")
    offer = Offer.objects.create(created_by=member, donor=donor)
    place = StorageLocation.objects.create(name="GM", kind=LocationKind.GARDE_MEUBLE)
    cat = Category.objects.create(name="Furniture")
    line = OfferLine.objects.create(offer=offer, category=cat, nature="chair")
    item = Item.objects.create(reference="R1", category=cat, current_location=place, line=line)
    departure = GardeMeubleDeparture.objects.create(
        created_by=member,
        item=item,
        deposit_date=clock.today(),
        collector=Beneficiary.objects.create(name="B"),
    )
    for order in (offer, departure):
        Confirmation.objects.create(
            order=order, party_type=PartyType.DONOR, party_name="p", contact="c"
        )
    assert Order.objects.count() == 2
    assert offer.confirmations.count() == 1
    assert offer.order_ptr.offer == offer
    assert list(offer.lines.all()) == [line]


def test_link_expires_after_seven_days(member):
    with freeze_time("2026-01-01 10:00:00"):
        offer = Offer.objects.create(created_by=member, donor=Donor.objects.create(name="D"))
        conf = Confirmation.objects.create(
            order=offer, party_type=PartyType.DONOR, party_name="p", contact="c"
        )
        assert conf.status == ConfirmationStatus.PENDING
        assert conf.expires_at == clock.now() + dt.timedelta(days=7)
    with freeze_time("2026-01-08 10:00:01"):
        assert clock.now() > conf.expires_at


def test_history_event_is_append_only(member):
    donor = Donor.objects.create(name="D")
    offer = Offer.objects.create(created_by=member, donor=donor)
    place = StorageLocation.objects.create(name="GM", kind=LocationKind.GARDE_MEUBLE)
    cat = Category.objects.create(name="c")
    line = OfferLine.objects.create(offer=offer, category=cat, nature="n")
    item = Item.objects.create(reference="R", category=cat, current_location=place, line=line)
    event = HistoryEvent.objects.create(item=item, event_type="ENTRY", member=member)
    event.description = "changed"
    with pytest.raises(ValueError):
        event.save()
