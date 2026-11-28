"""Step 6: Item, HistoryEvent, StockService, items at delivery (Offer.receive, create_items)."""

import threading

import pytest
from django.core.exceptions import PermissionDenied
from django.db import connection, connections, transaction
from django.db.models import ProtectedError
from freezegun import freeze_time

from app import clock
from app.enums import (
    HistoryEventType,
    ItemStatus,
    OfferDecision,
    OfferStatus,
    PartyType,
)
from app.exceptions import (
    HistoryIsAppendOnly,
    InvalidItemState,
    InvalidOrderState,
    InvalidToken,
    LocationRequired,
)
from app.models import (
    Confirmation,
    HistoryEvent,
    Item,
    Member,
    Offer,
    OfferLine,
    ReferenceCounter,
)
from app.services import ConfirmationService, OfferService, StockService
from tests.factories import (
    CategoryFactory,
    ConfirmationFactory,
    ConsignmentShopFactory,
    ItemFactory,
    MemberFactory,
    OfferLineFactory,
    StorageLocationFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db

offers = OfferService()
links = ConfirmationService()
stock = StockService()

T0 = "2026-03-02 09:00:00"


def reload(obj):
    return type(obj).objects.get(pk=obj.pk)


def kinds(item):
    return [e.event_type for e in item.history()]


def confirmed_offer(*, carriers=1, lines=((("kitchen chair"), 4),), **offer_fields):
    """An offer that every party confirmed (so the delivery can now be confirmed)."""
    offer = complete_offer(carriers=carriers, **offer_fields)
    offer.lines.all().delete()
    for nature, quantity in lines:
        OfferLineFactory(offer=offer, nature=nature, quantity=quantity)
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    offer = reload(offer)
    for conf in offer.current_confirmations().order_by("pk"):
        links.confirm(conf.token)
    return reload(offer)


def carrier_of(offer, index=0):
    return list(offer.current_confirmations().filter(party_type=PartyType.CARRIER).order_by("pk"))[
        index
    ]


# =================================== references ==========================================


def test_references_are_numbered_one_after_the_other():
    assert [Item.generate_reference() for _ in range(3)] == ["REF-0001", "REF-0002", "REF-0003"]


def test_the_counter_is_stored():
    Item.generate_reference()
    Item.generate_reference()
    assert ReferenceCounter.objects.get(name="item").last_value == 2


def test_the_reference_goes_past_four_digits():
    ReferenceCounter.objects.update_or_create(name="item", defaults={"last_value": 9999})
    assert Item.generate_reference() == "REF-10000"


def test_many_references_are_all_different():
    refs = [Item.generate_reference() for _ in range(200)]
    assert len(set(refs)) == 200


def test_a_rolled_back_transaction_does_not_use_up_a_reference():
    with pytest.raises(RuntimeError), transaction.atomic():
        assert Item.generate_reference() == "REF-0001"
        raise RuntimeError("something failed after taking a reference")
    assert Item.generate_reference() == "REF-0001"  # no gap


@pytest.mark.django_db(transaction=True)
def test_simultaneous_reference_requests_never_collide():
    if not connection.features.has_select_for_update:
        pytest.skip("needs row locks (MySQL or PostgreSQL); SQLite runs one writer at a time")
    ReferenceCounter.objects.get_or_create(name="item")  # as created by the migration
    results, errors = [], []
    barrier = threading.Barrier(8)

    def worker():
        try:
            barrier.wait()
            for _ in range(10):
                results.append(Item.generate_reference())
        except Exception as exc:  # reported below, in the main thread
            errors.append(exc)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    assert len(results) == 80
    assert len(set(results)) == 80
    assert ReferenceCounter.objects.get(name="item").last_value == 80


# ============================== no items before the delivery =============================


def test_no_items_exist_before_the_delivery():
    offer = confirmed_offer()
    assert offer.status == OfferStatus.CONFIRMED
    assert Item.objects.count() == 0


def test_receiving_without_a_delivery_confirmation_creates_nothing():
    offer = confirmed_offer()
    with pytest.raises(InvalidOrderState):
        offer.receive()
    assert Item.objects.count() == 0
    assert reload(offer).status == OfferStatus.CONFIRMED


def test_create_items_cannot_be_called_without_saying_who_confirmed_the_delivery():
    offer = confirmed_offer()
    with pytest.raises(InvalidOrderState):
        offer.lines.get().create_items()
    assert Item.objects.count() == 0


@pytest.mark.parametrize(
    "status",
    [
        OfferStatus.IN_PROGRESS,
        OfferStatus.AWAITING_CONFIRMATION,
        OfferStatus.REFUSED,
        OfferStatus.EXPIRED,
        OfferStatus.RECEIVED,
    ],
)
def test_only_a_confirmed_offer_can_be_received(status):
    offer = complete_offer(status=status)
    with pytest.raises(InvalidOrderState):
        offer.receive(confirmation=ConfirmationFactory(order=offer, party_type="CARRIER"))
    assert Item.objects.count() == 0


def test_create_items_refuses_an_offer_that_is_not_confirmed():
    offer = complete_offer()
    with pytest.raises(InvalidOrderState):
        offer.lines.get().create_items(member=MemberFactory())
    assert Item.objects.count() == 0


# =================================== 4 chairs, 4 items ===================================


def test_four_chairs_give_four_items_with_four_different_references():
    offer = confirmed_offer()
    items = links.confirm_delivery(carrier_of(offer).token)
    assert len(items) == 4
    assert Item.objects.count() == 4
    assert len({i.reference for i in items}) == 4
    assert {i.reference for i in items} == {f"REF-000{n}" for n in (1, 2, 3, 4)}


def test_the_items_are_in_stock_at_the_planned_place_with_the_data_of_the_line():
    offer = confirmed_offer(lines=(("kitchen chair", 2),))
    line = offer.lines.get()
    line.description = "solid oak"
    line.properties = {"colour": "brown", "legs": 4}
    line.save()
    with freeze_time("2026-03-10 10:00:00"):
        items = links.confirm_delivery(carrier_of(offer).token)
    for item in items:
        saved = reload(item)
        assert saved.status == ItemStatus.IN_STOCK
        assert saved.current_location == offer.planned_location
        assert saved.category == line.category
        assert saved.line == line
        assert saved.entry_date.isoformat() == "2026-03-10"
        assert saved.description == "kitchen chair - solid oak"
        assert saved.properties == {"colour": "brown", "legs": 4}


def test_the_description_is_just_the_nature_when_the_line_has_none():
    offer = confirmed_offer(lines=(("kitchen chair", 1),))
    (item,) = links.confirm_delivery(carrier_of(offer).token)
    assert item.description == "kitchen chair"


def test_each_item_has_its_own_copy_of_the_properties():
    offer = confirmed_offer(lines=(("table", 2),))
    line = offer.lines.get()
    line.properties = {"width": 1.2}
    line.save()
    a, b = links.confirm_delivery(carrier_of(offer).token)
    a.properties["width"] = 9
    a.save()
    assert reload(b).properties == {"width": 1.2}
    assert reload(line).properties == {"width": 1.2}


def test_several_lines_give_one_item_per_unit_of_each():
    offer = confirmed_offer(lines=(("kitchen chair", 4), ("table", 1)))
    items = links.confirm_delivery(carrier_of(offer).token)
    assert len(items) == 5
    assert len({i.reference for i in items}) == 5
    assert offer.lines.get(nature="kitchen chair").items.count() == 4
    assert offer.lines.get(nature="table").items.count() == 1


def test_receiving_makes_the_offer_received():
    offer = confirmed_offer()
    links.confirm_delivery(carrier_of(offer).token)
    assert reload(offer).status == OfferStatus.RECEIVED


def test_an_offer_cannot_be_received_twice_and_no_extra_items_appear():
    offer = confirmed_offer()
    token = carrier_of(offer).token
    links.confirm_delivery(token)
    with pytest.raises(InvalidOrderState):
        links.confirm_delivery(token)
    assert Item.objects.count() == 4


def test_the_items_of_a_line_cannot_be_created_twice():
    offer = confirmed_offer()
    line = offer.lines.get()
    line.create_items(confirmation=carrier_of(offer))
    with pytest.raises(InvalidOrderState):
        line.create_items(confirmation=carrier_of(offer))
    assert Item.objects.count() == 4


def test_a_failure_while_creating_the_items_leaves_nothing_behind(monkeypatch):
    offer = confirmed_offer()
    real = Item.generate_reference
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) == 3:
            raise RuntimeError("disk full")
        return real()

    monkeypatch.setattr(Item, "generate_reference", staticmethod(flaky))
    with pytest.raises(RuntimeError):
        links.confirm_delivery(carrier_of(offer).token)
    assert Item.objects.count() == 0
    assert HistoryEvent.objects.count() == 0
    assert reload(offer).status == OfferStatus.CONFIRMED
    monkeypatch.undo()
    assert Item.generate_reference() == "REF-0001"  # the counter did not move either


# ================================ who confirms the delivery ==============================


def test_the_donors_link_cannot_confirm_the_delivery():
    offer = confirmed_offer()
    donor = offer.current_confirmations().get(party_type=PartyType.DONOR)
    with pytest.raises(InvalidToken):
        links.confirm_delivery(donor.token)
    assert Item.objects.count() == 0


@pytest.mark.parametrize("bad", ["unknown", "", None, 42])
def test_an_unknown_token_cannot_confirm_a_delivery(bad):
    with pytest.raises(InvalidToken):
        links.confirm_delivery(bad)


def test_a_carrier_cannot_confirm_the_delivery_before_everybody_confirmed():
    offer = complete_offer(carriers=1)
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    carrier = carrier_of(reload(offer))
    links.confirm(carrier.token)  # the donor has not answered yet
    with pytest.raises(InvalidOrderState):
        links.confirm_delivery(carrier.token)
    assert Item.objects.count() == 0


def test_a_carrier_who_has_not_confirmed_the_order_cannot_confirm_the_delivery():
    offer = complete_offer()
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    with pytest.raises(InvalidToken):
        links.confirm_delivery(carrier_of(reload(offer)).token)


def test_the_delivery_can_be_confirmed_long_after_the_seven_days_of_the_link():
    with freeze_time(T0):
        offer = confirmed_offer()
    with freeze_time("2026-04-15 10:00:00"):
        items = links.confirm_delivery(carrier_of(offer).token)
    assert len(items) == 4


def test_any_of_several_carriers_can_confirm_and_only_once():
    offer = confirmed_offer(carriers=2)
    links.confirm_delivery(carrier_of(offer, 1).token)
    with pytest.raises(InvalidOrderState):
        links.confirm_delivery(carrier_of(offer, 0).token)
    assert Item.objects.count() == 4


def test_the_link_of_an_earlier_request_cannot_confirm_the_delivery():
    offer = complete_offer()
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    donor, carrier = reload(offer).current_confirmations().order_by("pk")
    links.confirm(carrier.token)
    links.refuse(donor.token, "not this time")  # back in progress: round 1 is over
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)  # round 2
    with pytest.raises(InvalidToken):
        links.confirm_delivery(carrier.token)  # the round 1 carrier link


def test_receive_rejects_a_confirmation_that_is_not_a_carriers_of_this_offer():
    offer, other = confirmed_offer(), confirmed_offer()
    donor = offer.current_confirmations().get(party_type=PartyType.DONOR)
    with pytest.raises(ValueError):
        offer.receive(confirmation=donor)
    with pytest.raises(ValueError):
        offer.receive(confirmation=carrier_of(other))
    assert Item.objects.count() == 0


# ===================================== no transport ======================================


def test_the_member_confirms_the_receipt_of_an_offer_without_transport():
    offer = confirmed_offer(transport_needed=False)
    member = MemberFactory()
    items = offers.confirm_receipt(member, offer.pk)
    assert len(items) == 4
    assert reload(offer).status == OfferStatus.RECEIVED
    entered = items[0].history().get(event_type=HistoryEventType.ENTERED_STOCK)
    assert entered.member == member
    assert entered.confirmation is None


def test_the_member_cannot_confirm_the_receipt_of_an_offer_with_a_transport():
    offer = confirmed_offer()
    with pytest.raises(InvalidOrderState):
        offers.confirm_receipt(MemberFactory(), offer.pk)
    assert Item.objects.count() == 0


def test_confirming_a_receipt_needs_an_active_member_and_a_confirmed_offer():
    offer = confirmed_offer(transport_needed=False)
    for member in (MemberFactory(is_active=False), None):
        with pytest.raises(PermissionDenied):
            offers.confirm_receipt(member, offer.pk)
    assert Item.objects.count() == 0
    not_confirmed = complete_offer(transport_needed=False)
    with pytest.raises(InvalidOrderState):
        offers.confirm_receipt(MemberFactory(), not_confirmed.pk)


def test_a_receipt_cannot_be_confirmed_twice():
    offer = confirmed_offer(transport_needed=False)
    offers.confirm_receipt(MemberFactory(), offer.pk)
    with pytest.raises(InvalidOrderState):
        offers.confirm_receipt(MemberFactory(), offer.pk)
    assert Item.objects.count() == 4


# ============================ the history of the new items ===============================


def test_each_new_item_records_every_confirmation_then_the_entry_into_stock():
    with freeze_time("2026-03-02 09:00:00"):
        offer = complete_offer(carriers=1)
        offer.lines.all().delete()
        OfferLineFactory(offer=offer, nature="kitchen chair", quantity=2)
        offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    donor, carrier = reload(offer).current_confirmations().order_by("pk")
    with freeze_time("2026-03-03 11:00:00"):
        links.confirm(donor.token)
    with freeze_time("2026-03-04 15:30:00"):
        links.confirm(carrier.token)
    with freeze_time("2026-03-06 08:00:00"):
        items = links.confirm_delivery(carrier.token)
    for item in items:
        events = list(item.history())
        assert [e.event_type for e in events] == [
            HistoryEventType.CONFIRMATION,
            HistoryEventType.CONFIRMATION,
            HistoryEventType.ENTERED_STOCK,
        ]
        assert events[0].date_time.isoformat().startswith("2026-03-03T11:00")
        assert events[0].confirmation == donor
        assert "Donor" in events[0].description
        assert events[1].date_time.isoformat().startswith("2026-03-04T15:30")
        assert events[1].confirmation == carrier
        assert events[2].date_time.isoformat().startswith("2026-03-06T08:00")
        assert events[2].confirmation == carrier  # the carrier who confirmed the delivery
        assert events[2].member is None
        assert offer.planned_location.name in events[2].description


def test_the_history_of_an_item_holds_only_its_own_events():
    offer = confirmed_offer(lines=(("chair", 2),))
    a, b = links.confirm_delivery(carrier_of(offer).token)
    assert {e.item_id for e in a.history()} == {a.pk}
    assert {e.item_id for e in b.history()} == {b.pk}
    assert a.history().count() == b.history().count() == 3  # donor, carrier, entry


# ================================== state changes of an item =============================


def an_item(**fields):
    return ItemFactory(**fields)


def test_reserving_an_item_in_stock_writes_a_history_event():
    item, member = an_item(), MemberFactory()
    with freeze_time(T0):
        item.reserve(member=member)
        now = clock.now()
    saved = reload(item)
    assert saved.status == ItemStatus.RESERVED
    (event,) = saved.history()
    assert event.event_type == HistoryEventType.RESERVED
    assert event.member == member
    assert event.date_time == now


def test_the_event_can_name_the_confirmation_of_the_party_who_triggered_it():
    item = an_item()
    conf = ConfirmationFactory()
    item.reserve(confirmation=conf)
    event = item.history().get()
    assert event.confirmation == conf
    assert event.member is None


@pytest.mark.parametrize("status", ["RESERVED", "AT_CONSIGNMENT", "LEFT"])
def test_only_an_item_in_stock_can_be_reserved(status):
    item = an_item(status=status)
    with pytest.raises(InvalidItemState):
        item.reserve()
    assert reload(item).status == status
    assert item.history().count() == 0  # a refused change writes nothing


def test_releasing_a_reservation_puts_the_item_back_in_stock():
    item = an_item(status=ItemStatus.RESERVED)
    item.release(member=MemberFactory())
    assert reload(item).status == ItemStatus.IN_STOCK
    assert kinds(item) == [HistoryEventType.RELEASED]


@pytest.mark.parametrize("status", ["IN_STOCK", "AT_CONSIGNMENT", "LEFT"])
def test_only_a_reserved_item_can_be_released(status):
    item = an_item(status=status)
    with pytest.raises(InvalidItemState):
        item.release()
    assert reload(item).status == status
    assert item.history().count() == 0


@pytest.mark.parametrize("status", ["RESERVED", "AT_CONSIGNMENT"])
def test_an_item_reserved_or_at_a_depot_vente_can_leave_for_good(status):
    item = an_item(status=status)
    item.leave()
    assert reload(item).status == ItemStatus.LEFT
    assert kinds(item) == [HistoryEventType.LEFT]


@pytest.mark.parametrize("status", ["IN_STOCK", "LEFT"])
def test_an_item_in_stock_or_already_gone_cannot_leave(status):
    item = an_item(status=status)
    with pytest.raises(InvalidItemState):
        item.leave()
    assert reload(item).status == status
    assert item.history().count() == 0


def test_moving_an_item_in_stock_to_another_garde_meuble():
    old, new = StorageLocationFactory(name="Hangar A"), StorageLocationFactory(name="Hangar B")
    item, member = an_item(current_location=old), MemberFactory()
    item.move_to(new, member)
    saved = reload(item)
    assert saved.current_location == new
    assert saved.status == ItemStatus.IN_STOCK
    (event,) = saved.history()
    assert event.event_type == HistoryEventType.MOVED
    assert event.member == member
    assert event.description == "From Hangar A to Hangar B"


def test_an_item_cannot_be_moved_to_the_place_it_is_already_in():
    place = StorageLocationFactory()
    item = an_item(current_location=place)
    with pytest.raises(InvalidItemState):
        item.move_to(place, MemberFactory())
    assert item.history().count() == 0


@pytest.mark.parametrize("status", ["RESERVED", "AT_CONSIGNMENT", "LEFT"])
def test_only_an_item_in_stock_can_be_moved_to_a_garde_meuble(status):
    item = an_item(status=status)
    with pytest.raises(InvalidItemState):
        item.move_to(StorageLocationFactory(), MemberFactory())
    assert reload(item).status == status
    assert item.history().count() == 0


def test_moving_needs_an_active_member():
    item = an_item()
    for member in (MemberFactory(is_active=False), None):
        with pytest.raises(PermissionDenied):
            item.move_to(StorageLocationFactory(), member)
    assert item.history().count() == 0


def test_a_reserved_item_goes_to_a_depot_vente_and_becomes_at_consignment():
    shop = ConsignmentShopFactory(name="Dépôt Tunis")
    item = an_item(status=ItemStatus.RESERVED, current_location=StorageLocationFactory(name="GM"))
    item.move_to(shop, MemberFactory())
    saved = reload(item)
    assert saved.status == ItemStatus.AT_CONSIGNMENT
    assert saved.current_location_id == shop.pk
    event = saved.history().get()
    assert event.event_type == HistoryEventType.SENT_TO_CONSIGNMENT
    assert event.description == "From GM to Dépôt Tunis"


def test_an_item_in_stock_cannot_be_sent_to_a_depot_vente_without_a_redistribution():
    item = an_item()
    with pytest.raises(InvalidItemState):
        item.move_to(ConsignmentShopFactory(), MemberFactory())
    assert reload(item).status == ItemStatus.IN_STOCK


def test_taking_an_item_back_from_a_depot_vente():
    garde_meuble = StorageLocationFactory(name="GM")
    shop = ConsignmentShopFactory(name="Dépôt Tunis")
    item, member = an_item(status=ItemStatus.AT_CONSIGNMENT, current_location=shop), MemberFactory()
    item.take_back(member)
    saved = reload(item)
    assert saved.status == ItemStatus.IN_STOCK
    assert saved.current_location == garde_meuble
    event = saved.history().get()
    assert event.event_type == HistoryEventType.TAKEN_BACK
    assert event.member == member
    assert event.description == "Taken back from Dépôt Tunis to GM"


def test_taking_back_to_a_chosen_garde_meuble_when_there_are_several():
    StorageLocationFactory(name="GM 1")
    chosen = StorageLocationFactory(name="GM 2")
    item = an_item(status=ItemStatus.AT_CONSIGNMENT, current_location=ConsignmentShopFactory())
    item.take_back(MemberFactory(), chosen)
    assert reload(item).current_location == chosen


def test_taking_back_needs_to_know_which_garde_meuble_when_there_are_several_or_none():
    shop = ConsignmentShopFactory()
    item = an_item(status=ItemStatus.AT_CONSIGNMENT, current_location=shop)
    with pytest.raises(LocationRequired):  # none exists (the item is at a shop)
        item.take_back(MemberFactory())
    StorageLocationFactory()
    StorageLocationFactory()
    with pytest.raises(LocationRequired):  # two exist
        item.take_back(MemberFactory())
    assert reload(item).status == ItemStatus.AT_CONSIGNMENT
    assert item.history().count() == 0


def test_an_item_cannot_be_taken_back_to_a_depot_vente():
    item = an_item(status=ItemStatus.AT_CONSIGNMENT, current_location=ConsignmentShopFactory())
    other_shop = ConsignmentShopFactory()
    with pytest.raises(InvalidItemState):
        item.take_back(MemberFactory(), other_shop)


@pytest.mark.parametrize("status", ["IN_STOCK", "RESERVED", "LEFT"])
def test_only_an_item_at_a_depot_vente_can_be_taken_back(status):
    StorageLocationFactory()
    item = an_item(status=status)
    with pytest.raises(InvalidItemState):
        item.take_back(MemberFactory())  # a sold item (LEFT) cannot come back
    assert reload(item).status == status
    assert item.history().count() == 0


def test_taking_back_needs_an_active_member():
    StorageLocationFactory()
    item = an_item(status=ItemStatus.AT_CONSIGNMENT, current_location=ConsignmentShopFactory())
    with pytest.raises(PermissionDenied):
        item.take_back(MemberFactory(is_active=False))
    assert item.history().count() == 0


def test_the_whole_life_of_an_item_is_written_in_its_history_in_order():
    garde_meuble = StorageLocationFactory(name="GM")
    shop = ConsignmentShopFactory()
    member = MemberFactory()
    item = an_item(current_location=garde_meuble)
    with freeze_time("2026-03-01 09:00:00"):
        item.reserve(member=member)
    with freeze_time("2026-03-02 09:00:00"):
        item.move_to(shop, member)
    with freeze_time("2026-03-03 09:00:00"):
        item.take_back(member)
    with freeze_time("2026-03-04 09:00:00"):
        item.reserve(member=member)
    with freeze_time("2026-03-05 09:00:00"):
        item.leave(member=member)
    assert kinds(item) == [
        HistoryEventType.RESERVED,
        HistoryEventType.SENT_TO_CONSIGNMENT,
        HistoryEventType.TAKEN_BACK,
        HistoryEventType.RESERVED,
        HistoryEventType.LEFT,
    ]
    assert reload(item).status == ItemStatus.LEFT
    dates = [e.date_time for e in item.history()]
    assert dates == sorted(dates)


def test_every_change_writes_exactly_one_event():
    item = an_item()
    for step, expected in (
        (item.reserve, 1),
        (item.release, 2),
        (item.reserve, 3),
        (item.leave, 4),
    ):
        step()
        assert item.history().count() == expected


def test_a_stale_copy_cannot_change_an_item_that_was_changed_meanwhile():
    item = an_item()
    stale = reload(item)
    item.reserve()
    with pytest.raises(InvalidItemState):
        stale.reserve()
    assert item.history().count() == 1


def test_a_stale_copy_sees_the_new_place_when_it_changes_state():
    old, new = StorageLocationFactory(name="A"), StorageLocationFactory(name="B")
    item = an_item(current_location=old)
    stale = reload(item)
    item.move_to(new, MemberFactory())
    stale.reserve()  # the stale copy still thinks it is at A
    assert reload(item).current_location == new
    assert reload(item).status == ItemStatus.RESERVED


# ====================================== append only ======================================


def an_event():
    item = an_item()
    item.reserve(member=MemberFactory())
    return item.history().get()


def test_a_history_event_cannot_be_modified():
    event = an_event()
    event.description = "rewritten"
    with pytest.raises(HistoryIsAppendOnly):
        event.save()
    assert reload(event).description == "Reserved for a redistribution"


def test_the_append_only_error_is_a_value_error_too():
    assert issubclass(HistoryIsAppendOnly, ValueError)


def test_a_history_event_cannot_be_deleted():
    event = an_event()
    with pytest.raises(HistoryIsAppendOnly):
        event.delete()
    assert HistoryEvent.objects.filter(pk=event.pk).exists()


def test_bulk_changes_to_the_history_are_refused_too():
    event = an_event()
    with pytest.raises(HistoryIsAppendOnly):
        HistoryEvent.objects.filter(pk=event.pk).update(description="x")
    with pytest.raises(HistoryIsAppendOnly):
        HistoryEvent.objects.filter(pk=event.pk).delete()
    with pytest.raises(HistoryIsAppendOnly):
        HistoryEvent.objects.all().delete()
    event.description = "x"
    with pytest.raises(HistoryIsAppendOnly):
        HistoryEvent.objects.bulk_update([event], ["description"])
    assert reload(event).description == "Reserved for a redistribution"


def test_an_item_with_a_history_cannot_be_deleted():
    event = an_event()
    with pytest.raises(ProtectedError):
        event.item.delete()
    assert HistoryEvent.objects.filter(pk=event.pk).exists()


def test_a_member_named_in_the_history_cannot_be_deleted():
    event = an_event()
    with pytest.raises(ProtectedError):
        event.member.delete()
    assert Member.objects.filter(pk=event.member_id).exists()


def test_a_confirmation_named_in_the_history_cannot_be_deleted():
    item, conf = an_item(), ConfirmationFactory()
    item.reserve(confirmation=conf)
    with pytest.raises(ProtectedError):
        conf.delete()
    assert Confirmation.objects.filter(pk=conf.pk).exists()


def test_new_events_can_still_be_added():
    item = an_item()
    HistoryEvent.objects.create(item=item, event_type=HistoryEventType.MOVED, description="a")
    HistoryEvent.objects.create(item=item, event_type=HistoryEventType.MOVED, description="b")
    assert item.history().count() == 2


# ===================================== items in stock ====================================


def test_items_in_stock_lists_what_has_not_left_in_this_place():
    place, elsewhere = StorageLocationFactory(), StorageLocationFactory()
    here = [
        an_item(current_location=place, status=ItemStatus.IN_STOCK),
        an_item(current_location=place, status=ItemStatus.RESERVED),
    ]
    an_item(current_location=place, status=ItemStatus.LEFT)
    an_item(current_location=elsewhere)
    assert set(place.items_in_stock()) == set(here)


def test_a_depot_vente_lists_the_items_it_holds():
    shop, garde_meuble = ConsignmentShopFactory(), StorageLocationFactory()
    held = an_item(current_location=shop, status=ItemStatus.AT_CONSIGNMENT)
    an_item(current_location=garde_meuble)
    assert list(shop.items_in_stock()) == [held]


def test_items_in_stock_is_sorted_by_category_then_reference():
    place = StorageLocationFactory()
    tables, chairs = CategoryFactory(name="Tables"), CategoryFactory(name="Chairs")
    t1 = an_item(current_location=place, category=tables)
    c1 = an_item(current_location=place, category=chairs)
    c2 = an_item(current_location=place, category=chairs)
    assert list(place.items_in_stock()) == [c1, c2, t1]


def test_an_empty_place_has_no_items():
    assert list(StorageLocationFactory().items_in_stock()) == []


def test_an_item_moves_from_one_places_stock_to_the_others():
    old, new = StorageLocationFactory(), StorageLocationFactory()
    item = an_item(current_location=old)
    item.move_to(new, MemberFactory())
    assert list(old.items_in_stock()) == []
    assert list(new.items_in_stock()) == [item]


# ====================================== StockService =====================================


def test_get_item_by_reference():
    item = an_item()
    assert stock.get_item(item.reference) == item
    with pytest.raises(Item.DoesNotExist):
        stock.get_item("REF-9999")


def test_the_stock_by_place_lists_every_place_even_empty_ones():
    b, a, empty = (
        StorageLocationFactory(name="B place"),
        StorageLocationFactory(name="A place"),
        StorageLocationFactory(name="C empty"),
    )
    item_b, item_a = an_item(current_location=b), an_item(current_location=a)
    an_item(current_location=a, status=ItemStatus.LEFT)
    assert stock.stock_by_place() == [(a, [item_a]), (b, [item_b]), (empty, [])]


def test_items_at_a_place():
    place = StorageLocationFactory()
    item = an_item(current_location=place)
    assert list(stock.items_at(place)) == [item]


def test_changing_the_place_through_the_service_is_written_in_the_history():
    new = StorageLocationFactory(name="New hangar")
    item, member = an_item(), MemberFactory()
    moved = stock.change_place(member, item.reference, new)
    assert moved.current_location == new
    event = item.history().get()
    assert event.member == member
    assert event.event_type == HistoryEventType.MOVED


def test_changing_the_place_needs_an_active_member_and_a_known_item():
    item = an_item()
    with pytest.raises(PermissionDenied):
        stock.change_place(MemberFactory(is_active=False), item.reference, StorageLocationFactory())
    with pytest.raises(Item.DoesNotExist):
        stock.change_place(MemberFactory(), "REF-9999", StorageLocationFactory())
    assert item.history().count() == 0


def test_taking_an_item_back_through_the_service():
    garde_meuble = StorageLocationFactory()
    item = an_item(status=ItemStatus.AT_CONSIGNMENT, current_location=ConsignmentShopFactory())
    back = stock.take_back(MemberFactory(), item.reference)
    assert back.status == ItemStatus.IN_STOCK
    assert back.current_location == garde_meuble


def test_a_sold_item_cannot_be_taken_back_through_the_service():
    StorageLocationFactory()
    item = an_item(status=ItemStatus.LEFT)
    with pytest.raises(InvalidItemState):
        stock.take_back(MemberFactory(), item.reference)


# ====================================== integration ======================================


def test_from_the_offer_to_the_stock_view_and_back_to_the_history():
    offer = confirmed_offer(lines=(("kitchen chair", 4),))
    items = links.confirm_delivery(carrier_of(offer).token)
    place = offer.planned_location
    assert {i.reference for i in stock.items_at(place)} == {i.reference for i in items}
    target = StorageLocationFactory(name="Second hangar")
    stock.change_place(MemberFactory(), items[0].reference, target)
    assert [i.reference for i in stock.items_at(target)] == [items[0].reference]
    assert len(list(stock.items_at(place))) == 3
    assert kinds(items[0])[-1] == HistoryEventType.MOVED
    assert kinds(items[1])[-1] == HistoryEventType.ENTERED_STOCK


def test_offer_lines_keep_their_items_and_cannot_lose_them():
    offer = confirmed_offer(lines=(("kitchen chair", 1),))
    links.confirm_delivery(carrier_of(offer).token)
    line = OfferLine.objects.get(offer=offer)
    with pytest.raises(ProtectedError):
        line.delete()
    assert Offer.objects.filter(pk=offer.pk).exists()
