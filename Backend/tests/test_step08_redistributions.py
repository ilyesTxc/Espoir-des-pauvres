"""Step 8: redistributions (Redistribution, its four destinations, ConsignmentShop,
RedistributionService) and their double verification.

Rules from class_2_redistributions.mmd, sequence_2.mmd, sequence_3.mmd and
activity_3_redistribution.mmd: the item must be IN_STOCK; recording reserves it and sends a link
valid 7 days to the receiving party; all confirm: DONE and the item leaves (LEFT), or goes
AT_CONSIGNMENT for a dépôt-vente (still searchable); a refusal or 7 days without answers: the item
is back IN_STOCK. Every change of the item is in its history.
"""

import datetime as dt
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from freezegun import freeze_time

from app import clock
from app.enums import (
    ConfirmationStatus,
    HistoryEventType,
    ItemStatus,
    LocationKind,
    NotificationKind,
    OfferDecision,
    PartyType,
    RedistributionDestination,
    RedistributionStatus,
)
from app.exceptions import (
    InvalidItemState,
    InvalidOrderState,
    InvalidToken,
    LinkCancelled,
    LinkExpired,
    LocationRequired,
)
from app.models import (
    BiannualSale,
    Confirmation,
    ConsignmentDeposit,
    DirectGift,
    GardeMeubleDeparture,
    Item,
    Notification,
    Order,
    Redistribution,
)
from app.services import ConfirmationService, OfferService, RedistributionService, SearchService
from tests.factories import (
    BeneficiaryFactory,
    CarrierFactory,
    ConsignmentShopFactory,
    ItemFactory,
    MemberFactory,
    RequesterFactory,
    StorageLocationFactory,
    TransportFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db

redistributions = RedistributionService()
links = ConfirmationService()
search = SearchService()

D = RedistributionDestination
DAY = dt.date(2026, 3, 2)
T0 = "2026-03-02 09:00:00"
CLASSES = {
    D.GARDE_MEUBLE: GardeMeubleDeparture,
    D.BIANNUAL_SALE: BiannualSale,
    D.DEPOT_VENTE: ConsignmentDeposit,
    D.DIRECT_GIFT: DirectGift,
}
PARTY = {
    D.GARDE_MEUBLE: PartyType.BENEFICIARY,
    D.BIANNUAL_SALE: PartyType.BUYER,
    D.DEPOT_VENTE: PartyType.CONSIGNMENT_SHOP,
    D.DIRECT_GIFT: PartyType.BENEFICIARY,
}
LEAVING = (D.GARDE_MEUBLE, D.BIANNUAL_SALE, D.DIRECT_GIFT)


@pytest.fixture
def member():
    return MemberFactory(email="member@example.tn")


def data_for(destination, **overrides):
    """What the member enters for each destination (activity diagram 3)."""
    data = {
        D.GARDE_MEUBLE: lambda: {"deposit_date": DAY, "collector": BeneficiaryFactory()},
        D.BIANNUAL_SALE: lambda: {
            "buyer_name": "Buyer",
            "buyer_email": "buyer@example.tn",
            "estimated_amount": Decimal("40"),
            "obtained_amount": Decimal("35"),
        },
        D.DEPOT_VENTE: lambda: {
            "shop": ConsignmentShopFactory(),
            "deposit_date": DAY,
            "estimated_amount": Decimal("100"),
        },
        D.DIRECT_GIFT: lambda: {
            "requester": RequesterFactory(),
            "beneficiary": BeneficiaryFactory(),
            "request_date": DAY,
        },
    }[destination]()
    data.update(overrides)
    return data


def record(destination, member, item=None, **overrides):
    item = item or ItemFactory()
    return redistributions.record(
        member, item.reference, destination, data_for(destination, **overrides)
    )


def answers(redistribution):
    return list(
        Redistribution.objects.get(pk=redistribution.pk).current_confirmations().order_by("pk")
    )


def confirm_all(redistribution):
    for confirmation in answers(redistribution):
        links.confirm(confirmation.token)


def status_of(redistribution):
    return Redistribution.objects.get(pk=redistribution.pk).status


def item_of(redistribution):
    return Item.objects.get(pk=redistribution.item_id)


def kinds(item):
    return [e.event_type for e in Item.objects.get(pk=item.pk).history()]


def two_carriers():
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory())
    transport.add_carrier(CarrierFactory())
    return transport


def deposited(member, **overrides):
    """A deposit the dépôt-vente confirmed: the item is AT_CONSIGNMENT there."""
    deposit = record(D.DEPOT_VENTE, member, **overrides)
    confirm_all(deposit)
    return ConsignmentDeposit.objects.get(pk=deposit.pk)


def shop_link(deposit):
    return answers(deposit)[0].token


# ================================ starting a redistribution ===================================


def test_start_gives_an_item_in_stock():
    item = ItemFactory()
    assert redistributions.start(item.reference) == item


@pytest.mark.parametrize(
    "status", [ItemStatus.RESERVED, ItemStatus.AT_CONSIGNMENT, ItemStatus.LEFT]
)
def test_start_refuses_an_item_that_is_no_longer_in_stock(status):
    item = ItemFactory(status=status)
    with pytest.raises(InvalidItemState) as error:
        redistributions.start(item.reference)
    assert str(error.value) == "This item is no longer in stock"


def test_start_with_an_unknown_reference():
    with pytest.raises(Item.DoesNotExist):
        redistributions.start("REF-9999")


# ================================ recording, per destination ==================================


@pytest.mark.parametrize("destination", list(D))
def test_recording_reserves_the_item_and_asks_the_party_for_7_days(member, destination, gateway):
    item = ItemFactory()
    with freeze_time(T0):
        redistribution = record(destination, member, item)
        now = clock.now()
    assert isinstance(redistribution, CLASSES[destination])
    assert status_of(redistribution) == RedistributionStatus.AWAITING_CONFIRMATION
    assert item_of(redistribution).status == ItemStatus.RESERVED
    assert kinds(item) == [HistoryEventType.RESERVED]
    assert item_of(redistribution).history().get().member == member
    [confirmation] = answers(redistribution)
    assert confirmation.party_type == PARTY[destination]
    assert confirmation.status == ConfirmationStatus.PENDING
    assert confirmation.expires_at == now + dt.timedelta(days=7)
    assert Redistribution.objects.get(pk=redistribution.pk).expires_at == now + dt.timedelta(days=7)
    [(to, _, body)] = gateway.sent
    assert to == confirmation.contact
    assert confirmation.link in body


def test_each_destination_asks_its_own_party(member):
    garde = record(D.GARDE_MEUBLE, member)
    sale = record(D.BIANNUAL_SALE, member)
    deposit = record(D.DEPOT_VENTE, member)
    gift = record(D.DIRECT_GIFT, member)
    assert answers(garde)[0].party_name == garde.collector.name
    assert answers(sale)[0].party_name == "Buyer"
    assert answers(sale)[0].contact == "buyer@example.tn"
    assert answers(deposit)[0].party_name == deposit.shop.name
    assert answers(deposit)[0].contact == deposit.shop.email
    assert answers(gift)[0].party_name == gift.beneficiary.name


def test_a_direct_gift_with_a_transport_also_asks_each_carrier(member):
    gift = record(D.DIRECT_GIFT, member, transport=two_carriers())
    assert [c.party_type for c in answers(gift)] == [
        PartyType.BENEFICIARY,
        PartyType.CARRIER,
        PartyType.CARRIER,
    ]
    assert gift.required_parties() == [PartyType.BENEFICIARY, PartyType.CARRIER, PartyType.CARRIER]


def test_a_party_without_email_gets_its_link_through_the_members_panel(member, gateway):
    garde = record(D.GARDE_MEUBLE, member, collector=BeneficiaryFactory(email=""))
    assert gateway.sent == []
    notice = Notification.objects.get(recipient=member, kind=NotificationKind.LINK_TO_DELIVER)
    assert notice.link == answers(garde)[0].link


def test_an_item_no_longer_in_stock_cannot_be_redistributed_and_nothing_is_saved(member):
    item = ItemFactory(status=ItemStatus.LEFT)
    with pytest.raises(InvalidItemState, match="This item is no longer in stock"):
        record(D.GARDE_MEUBLE, member, item)
    assert Redistribution.objects.count() == 0
    assert Confirmation.objects.count() == 0


def test_the_same_item_cannot_be_redistributed_twice_at_once(member):
    item = ItemFactory()
    record(D.GARDE_MEUBLE, member, item)
    with pytest.raises(InvalidItemState, match="This item is no longer in stock"):
        record(D.BIANNUAL_SALE, member, item)
    assert Redistribution.objects.count() == 1


def test_a_reservation_that_fails_at_the_last_moment_leaves_nothing(member):
    item = ItemFactory()
    garde = GardeMeubleDeparture(
        created_by=member, item=item, deposit_date=DAY, collector=BeneficiaryFactory()
    )
    Item.objects.filter(pk=item.pk).update(status=ItemStatus.RESERVED)  # someone else was faster
    with pytest.raises(InvalidItemState, match="This item is no longer in stock"):
        garde.record()
    assert Redistribution.objects.count() == 0
    assert garde.confirmation_round == 0


# ================================ every party confirms ========================================


@pytest.mark.parametrize("destination", LEAVING)
def test_confirmed_the_item_leaves_for_good(member, destination):
    redistribution = record(destination, member)
    confirm_all(redistribution)
    assert status_of(redistribution) == RedistributionStatus.DONE
    item = item_of(redistribution)
    assert item.status == ItemStatus.LEFT
    assert kinds(item) == [
        HistoryEventType.RESERVED,
        HistoryEventType.CONFIRMATION,
        HistoryEventType.LEFT,
    ]
    left = item.history().last()
    assert left.confirmation == answers(redistribution)[0]


def test_confirmed_at_a_depot_vente_the_item_is_at_consignment_there(member):
    deposit = record(D.DEPOT_VENTE, member)
    confirm_all(deposit)
    assert status_of(deposit) == RedistributionStatus.DONE
    item = item_of(deposit)
    assert item.status == ItemStatus.AT_CONSIGNMENT
    assert item.current_location_id == deposit.shop.pk
    assert kinds(item) == [
        HistoryEventType.RESERVED,
        HistoryEventType.CONFIRMATION,
        HistoryEventType.SENT_TO_CONSIGNMENT,
    ]


def test_an_item_at_a_depot_vente_is_still_found_by_the_search_a_left_item_is_not(member):
    deposit = record(D.DEPOT_VENTE, member)
    garde = record(D.GARDE_MEUBLE, member)
    confirm_all(deposit)
    confirm_all(garde)
    assert [i.reference for i in search.search()] == [deposit.item_id]


def test_the_confirmation_is_in_the_history_with_its_date_and_time(member):
    with freeze_time(T0):
        garde = record(D.GARDE_MEUBLE, member)
    with freeze_time("2026-03-04 14:30:00"):
        confirm_all(garde)
    event = item_of(garde).history().get(event_type=HistoryEventType.CONFIRMATION)
    assert event.date_time.isoformat()[:16] == "2026-03-04T14:30"
    assert event.confirmation == answers(garde)[0]


def test_the_member_is_told_when_the_redistribution_is_confirmed(member):
    garde = record(D.GARDE_MEUBLE, member)
    confirm_all(garde)
    notice = Notification.objects.get(recipient=member, kind=NotificationKind.ORDER_CONFIRMED)
    assert f"#{garde.pk}" in notice.message


def test_the_item_waits_until_every_party_has_confirmed(member):
    gift = record(D.DIRECT_GIFT, member, transport=two_carriers())
    beneficiary, first, second = answers(gift)
    links.confirm(beneficiary.token)
    links.confirm(first.token)
    assert status_of(gift) == RedistributionStatus.AWAITING_CONFIRMATION
    assert item_of(gift).status == ItemStatus.RESERVED
    links.confirm(second.token)
    assert status_of(gift) == RedistributionStatus.DONE
    assert item_of(gift).status == ItemStatus.LEFT
    assert kinds(gift.item) == [
        HistoryEventType.RESERVED,
        HistoryEventType.CONFIRMATION,
        HistoryEventType.CONFIRMATION,
        HistoryEventType.CONFIRMATION,
        HistoryEventType.LEFT,
    ]


# ==================================== a party refuses =========================================


def test_a_refusal_cancels_the_redistribution_and_the_item_is_back_in_stock(member):
    gift = record(D.DIRECT_GIFT, member, transport=two_carriers())
    beneficiary, first, second = answers(gift)
    links.confirm(first.token)
    links.refuse(beneficiary.token, "We no longer need it")
    assert status_of(gift) == RedistributionStatus.CANCELLED
    item = item_of(gift)
    assert item.status == ItemStatus.IN_STOCK
    assert kinds(item) == [
        HistoryEventType.RESERVED,
        HistoryEventType.CONFIRMATION,
        HistoryEventType.RELEASED,
    ]
    assert item.history().last().confirmation == beneficiary
    assert Confirmation.objects.get(pk=second.pk).status == ConfirmationStatus.CANCELLED
    with pytest.raises(LinkCancelled):
        links.confirm(second.token)


def test_the_member_is_told_of_the_refusal_and_its_reason(member):
    garde = record(D.GARDE_MEUBLE, member)
    links.refuse(answers(garde)[0].token, "Not available that day")
    notice = Notification.objects.get(recipient=member, kind=NotificationKind.REFUSAL)
    assert "Not available that day" in notice.message
    assert f"#{garde.pk}" in notice.message


def test_after_a_refusal_the_item_can_be_redistributed_again(member):
    garde = record(D.GARDE_MEUBLE, member)
    links.refuse(answers(garde)[0].token, "No")
    again = record(D.BIANNUAL_SALE, member, item_of(garde))
    assert item_of(again).status == ItemStatus.RESERVED


def test_a_cancelled_redistribution_cannot_be_recorded_again(member):
    garde = record(D.GARDE_MEUBLE, member)
    links.refuse(answers(garde)[0].token, "No")
    garde = GardeMeubleDeparture.objects.get(pk=garde.pk)
    with pytest.raises(InvalidOrderState):
        garde.record()


# ================================== 7 days without answers ====================================


def test_after_7_days_the_daily_check_expires_it_and_the_item_is_back_in_stock(member):
    with freeze_time(T0):
        garde = record(D.GARDE_MEUBLE, member)
    with freeze_time("2026-03-09 09:00:00"):
        expired = links.check_expired()
    assert [o.pk for o in expired] == [garde.pk]
    assert isinstance(expired[0], GardeMeubleDeparture)
    assert status_of(garde) == RedistributionStatus.EXPIRED
    assert item_of(garde).status == ItemStatus.IN_STOCK
    assert kinds(garde.item) == [HistoryEventType.RESERVED, HistoryEventType.RELEASED]
    assert answers(garde)[0].status == ConfirmationStatus.EXPIRED


def test_before_7_days_the_daily_check_changes_nothing(member):
    with freeze_time(T0):
        garde = record(D.GARDE_MEUBLE, member)
    with freeze_time("2026-03-09 08:59:59"):
        assert links.check_expired() == []
    assert status_of(garde) == RedistributionStatus.AWAITING_CONFIRMATION
    assert item_of(garde).status == ItemStatus.RESERVED


def test_an_expired_link_records_nothing(member):
    with freeze_time(T0):
        garde = record(D.GARDE_MEUBLE, member)
    with freeze_time("2026-03-10 09:00:00"), pytest.raises(LinkExpired):
        links.confirm(answers(garde)[0].token)
    assert item_of(garde).status == ItemStatus.RESERVED  # until the daily check runs


def test_the_daily_check_expires_offers_and_redistributions_together(member):
    with freeze_time(T0):
        offer = complete_offer()
        OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
        garde = record(D.GARDE_MEUBLE, member)
    with freeze_time("2026-03-09 09:00:00"):
        expired = links.check_expired()
    assert {o.pk for o in expired} == {offer.pk, garde.pk}


def test_confirmed_or_cancelled_redistributions_never_expire(member):
    with freeze_time(T0):
        done = record(D.GARDE_MEUBLE, member)
        confirm_all(done)
        cancelled = record(D.GARDE_MEUBLE, member)
        links.refuse(answers(cancelled)[0].token, "No")
    with freeze_time("2026-04-01 09:00:00"):
        assert links.check_expired() == []
    assert status_of(done) == RedistributionStatus.DONE
    assert status_of(cancelled) == RedistributionStatus.CANCELLED


# ============================ the dépôt-vente: sale or take back ==============================


def test_the_depot_vente_confirms_the_sale_through_its_link_and_the_item_leaves(member):
    deposit = deposited(member)
    links.confirm_sale(shop_link(deposit), dt.date(2026, 4, 1), Decimal("80.500"))
    deposit.refresh_from_db()
    assert deposit.sale_date == dt.date(2026, 4, 1)
    assert deposit.paid_amount == Decimal("80.500")
    item = item_of(deposit)
    assert item.status == ItemStatus.LEFT
    assert kinds(item)[-1] == HistoryEventType.LEFT
    assert item.history().last().confirmation == answers(deposit)[0]
    assert search.search() == []


def test_the_sale_link_still_works_after_the_7_days(member):
    with freeze_time(T0):
        deposit = deposited(member)
    with freeze_time("2026-06-01 09:00:00"):
        links.confirm_sale(shop_link(deposit), dt.date(2026, 6, 1), 50)
    assert item_of(deposit).status == ItemStatus.LEFT


def test_a_sold_item_cannot_be_sold_again(member):
    deposit = deposited(member)
    links.confirm_sale(shop_link(deposit), DAY, 10)
    with pytest.raises(InvalidItemState, match="This item has been sold"):
        links.confirm_sale(shop_link(deposit), DAY, 10)


def test_only_the_confirmed_depot_vente_link_can_confirm_a_sale(member):
    deposit = record(D.DEPOT_VENTE, member)
    with pytest.raises(InvalidToken):  # the deposit itself is not confirmed yet
        links.confirm_sale(shop_link(deposit), DAY, 10)
    garde = record(D.GARDE_MEUBLE, member)
    confirm_all(garde)
    for token in ("", "unknown", answers(garde)[0].token):
        with pytest.raises(InvalidToken):
            links.confirm_sale(token, DAY, 10)


def test_the_model_refuses_a_sale_without_the_depot_vente_confirmation(member):
    deposit = deposited(member)
    with pytest.raises(InvalidOrderState):
        deposit.record_sale(DAY, 10)


@pytest.mark.parametrize("amount", [-1, "ten", None, True, Decimal("1.0001"), float("inf")])
def test_a_wrong_sale_amount_is_refused(member, amount):
    deposit = deposited(member)
    with pytest.raises(ValidationError):
        links.confirm_sale(shop_link(deposit), DAY, amount)
    assert item_of(deposit).status == ItemStatus.AT_CONSIGNMENT


@pytest.mark.parametrize("date", [None, "2026-04-01", dt.datetime(2026, 4, 1, 10, 0)])
def test_a_sale_needs_a_date(member, date):
    deposit = deposited(member)
    with pytest.raises(ValidationError):
        links.confirm_sale(shop_link(deposit), date, 10)


def test_a_member_takes_an_unsold_item_back_to_a_garde_meuble(member):
    deposit = deposited(member)
    garde_meuble = StorageLocationFactory()
    item = redistributions.take_back(member, deposit.item_id, garde_meuble)
    assert item.status == ItemStatus.IN_STOCK
    assert item.current_location == garde_meuble
    assert kinds(item)[-1] == HistoryEventType.TAKEN_BACK
    assert item.history().last().member == member
    assert [i.reference for i in search.search()] == [item.reference]


def test_a_sold_item_cannot_be_taken_back(member):
    deposit = deposited(member)
    links.confirm_sale(shop_link(deposit), DAY, 10)
    with pytest.raises(InvalidItemState, match="This item has been sold"):
        redistributions.take_back(member, deposit.item_id, StorageLocationFactory())


def test_an_item_never_deposited_cannot_be_taken_back(member):
    item = ItemFactory()
    with pytest.raises(InvalidItemState, match="not at a dépôt-vente"):
        redistributions.take_back(member, item.reference)


def test_taking_back_needs_an_active_member_and_a_garde_meuble(member):
    deposit = deposited(member)
    with pytest.raises(PermissionDenied):
        redistributions.take_back(MemberFactory(is_active=False), deposit.item_id)
    StorageLocationFactory()  # a second garde-meuble: the member must say which one
    with pytest.raises(LocationRequired):
        redistributions.take_back(member, deposit.item_id)
    assert item_of(deposit).status == ItemStatus.AT_CONSIGNMENT


def test_with_a_single_garde_meuble_the_item_goes_back_there(member):
    deposit = deposited(member)  # its item came from the only garde-meuble
    item = redistributions.take_back(member, deposit.item_id)
    assert item.status == ItemStatus.IN_STOCK
    assert item.current_location.kind == LocationKind.GARDE_MEUBLE


def test_after_a_take_back_the_old_link_cannot_sell_the_item(member):
    deposit = deposited(member)
    redistributions.take_back(member, deposit.item_id, StorageLocationFactory())
    with pytest.raises(InvalidItemState, match="no longer at this dépôt-vente"):
        links.confirm_sale(shop_link(deposit), DAY, 10)


def test_pending_sales_lists_the_items_waiting_at_the_shop(member):
    shop = ConsignmentShopFactory()
    waiting = deposited(member, shop=shop)
    sold = deposited(member, shop=shop)
    taken_back = deposited(member, shop=shop)
    not_confirmed = record(D.DEPOT_VENTE, member, shop=shop)
    elsewhere = deposited(member)
    links.confirm_sale(shop_link(sold), DAY, 10)
    redistributions.take_back(member, taken_back.item_id, StorageLocationFactory())
    assert list(shop.pending_sales()) == [waiting]
    assert not_confirmed not in shop.pending_sales()
    assert list(elsewhere.shop.pending_sales()) == [elsewhere]


def test_an_item_deposited_again_at_the_same_shop_is_pending_once(member):
    shop = ConsignmentShopFactory()
    first = deposited(member, shop=shop)
    item = redistributions.take_back(member, first.item_id, StorageLocationFactory())
    second = deposited(member, item=item, shop=shop)
    assert list(shop.pending_sales()) == [second]
    with pytest.raises(InvalidItemState, match="no longer at this dépôt-vente"):
        links.confirm_sale(shop_link(first), DAY, 10)  # the first deposit's link is over
    links.confirm_sale(shop_link(second), DAY, 10)
    assert list(shop.pending_sales()) == []


# ==================================== wrong data ==============================================


def test_an_unknown_destination_or_field_is_refused(member):
    item = ItemFactory()
    with pytest.raises(ValueError, match="Unknown destination"):
        redistributions.record(member, item.reference, "DONATION", {})
    with pytest.raises(ValueError, match="Unknown GARDE_MEUBLE fields"):
        redistributions.record(
            member, item.reference, D.GARDE_MEUBLE, data_for(D.GARDE_MEUBLE, shop=None)
        )
    assert item_of_ref(item).status == ItemStatus.IN_STOCK


def item_of_ref(item):
    return Item.objects.get(pk=item.pk)


@pytest.mark.parametrize("who", [None, "inactive"])
def test_only_an_active_member_can_redistribute(who):
    member = MemberFactory(is_active=False) if who else None
    item = ItemFactory()
    with pytest.raises(PermissionDenied):
        record(D.GARDE_MEUBLE, member, item)
    assert item_of_ref(item).status == ItemStatus.IN_STOCK


@pytest.mark.parametrize(
    ("destination", "missing", "field"),
    [
        (D.GARDE_MEUBLE, "collector", "collector"),
        (D.GARDE_MEUBLE, "deposit_date", "deposit_date"),
        (D.BIANNUAL_SALE, "buyer_name", "buyer_name"),
        (D.DEPOT_VENTE, "shop", "shop"),
        (D.DIRECT_GIFT, "beneficiary", "beneficiary"),
        (D.DIRECT_GIFT, "requester", "requester"),
    ],
)
def test_missing_data_is_refused_and_nothing_changes(member, destination, missing, field):
    item = ItemFactory()
    data = data_for(destination)
    data.pop(missing)
    with pytest.raises(ValidationError) as error:
        redistributions.record(member, item.reference, destination, data)
    assert field in error.value.message_dict
    assert item_of_ref(item).status == ItemStatus.IN_STOCK
    assert Redistribution.objects.count() == 0


def test_a_blank_buyer_name_is_refused(member):
    with pytest.raises(ValidationError, match="buyer"):
        record(D.BIANNUAL_SALE, member, buyer_name="   ")


def test_a_direct_gift_transport_needs_a_carrier(member):
    with pytest.raises(ValidationError) as error:
        record(D.DIRECT_GIFT, member, transport=TransportFactory())
    assert "transport" in error.value.message_dict


@pytest.mark.parametrize(
    ("destination", "field"),
    [
        (D.BIANNUAL_SALE, "estimated_amount"),
        (D.BIANNUAL_SALE, "obtained_amount"),
        (D.DEPOT_VENTE, "estimated_amount"),
    ],
)
def test_a_negative_amount_is_refused(member, destination, field):
    with pytest.raises(ValidationError) as error:
        record(destination, member, **{field: Decimal("-1")})
    assert field in error.value.message_dict


def test_a_wrong_email_for_the_buyer_is_refused(member):
    with pytest.raises(ValidationError) as error:
        record(D.BIANNUAL_SALE, member, buyer_email="not-an-email")
    assert "buyer_email" in error.value.message_dict


# ==================================== order rules =============================================


def test_a_redistribution_cannot_be_recorded_twice(member):
    garde = record(D.GARDE_MEUBLE, member)
    with pytest.raises(InvalidOrderState):
        garde.record()
    assert len(answers(garde)) == 1


def test_confirmations_are_never_asked_before_the_item_is_reserved(member):
    garde = GardeMeubleDeparture.objects.create(
        created_by=member, item=ItemFactory(), deposit_date=DAY, collector=BeneficiaryFactory()
    )
    with pytest.raises(InvalidOrderState, match="reserved first"):
        garde.request_confirmations()


def test_complete_only_once_and_only_when_confirmed(member):
    garde = record(D.GARDE_MEUBLE, member)
    with pytest.raises(InvalidOrderState):
        garde.complete()
    confirm_all(garde)
    garde = GardeMeubleDeparture.objects.get(pk=garde.pk)
    with pytest.raises(InvalidItemState):
        garde.complete()


def test_a_redistribution_is_named_by_its_number_and_found_as_its_destination(member):
    deposit = record(D.DEPOT_VENTE, member)
    assert deposit.label == f"#{deposit.pk}"
    assert str(deposit) == f"ConsignmentDeposit #{deposit.pk} (AWAITING_CONFIRMATION)"
    assert isinstance(Order.objects.get(pk=deposit.pk).specific(), ConsignmentDeposit)
    assert isinstance(Redistribution.objects.get(pk=deposit.pk).specific(), ConsignmentDeposit)


def test_a_redistribution_without_destination_has_nobody_to_ask(member):
    bare = Redistribution(created_by=member, item=ItemFactory())
    assert bare.required_parties() == []
    assert bare.specific() is bare


def test_a_redistribution_link_cannot_confirm_an_offer_delivery(member):
    garde = record(D.GARDE_MEUBLE, member)
    confirm_all(garde)
    with pytest.raises(InvalidToken):
        links.confirm_delivery(answers(garde)[0].token)


# ============================ the model rules, called directly ================================


def test_record_itself_needs_an_active_member(member):
    garde = GardeMeubleDeparture(
        created_by=MemberFactory(is_active=False),
        item=ItemFactory(),
        deposit_date=DAY,
        collector=BeneficiaryFactory(),
    )
    with pytest.raises(PermissionDenied):
        garde.record()
    assert Redistribution.objects.count() == 0


def test_confirmations_are_asked_only_once(member):
    garde = record(D.GARDE_MEUBLE, member)
    with pytest.raises(InvalidOrderState, match="already requested"):
        garde.request_confirmations()


def test_a_subclass_is_already_specific(member):
    garde = record(D.GARDE_MEUBLE, member)
    assert garde.specific() is garde


def test_the_deposit_refuses_a_take_back_before_it_is_confirmed_or_after_the_sale(member):
    waiting = ConsignmentDeposit.objects.get(pk=record(D.DEPOT_VENTE, member).pk)
    with pytest.raises(InvalidItemState, match="no longer at this dépôt-vente"):
        waiting.take_back(member, StorageLocationFactory())
    sold = deposited(member)
    links.confirm_sale(shop_link(sold), DAY, 10)
    sold = ConsignmentDeposit.objects.get(pk=sold.pk)
    with pytest.raises(InvalidItemState, match="This item has been sold"):
        sold.take_back(member, StorageLocationFactory())


def test_the_sale_needs_the_confirmation_of_this_deposits_depot_vente(member):
    deposit = deposited(member)
    other = deposited(member)
    with pytest.raises(InvalidOrderState, match="not the confirmation"):
        deposit.record_sale(DAY, 10, confirmation=answers(other)[0])
    assert item_of(deposit).status == ItemStatus.AT_CONSIGNMENT
