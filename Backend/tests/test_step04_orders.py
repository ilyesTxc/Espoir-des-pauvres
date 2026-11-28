"""Step 4: Order, OfferLine and Offer, alone and with Confirmation, Donor, Transport, Location."""

import datetime as dt

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from freezegun import freeze_time

from app import clock
from app.enums import ConfirmationStatus, NotificationKind, OfferStatus, PartyType
from app.exceptions import (
    IncompleteOffer,
    InvalidOrderState,
    LinkCancelled,
    LinkExpired,
    OrderError,
)
from app.models import Confirmation, Notification, Offer, OfferLine, Order
from tests.factories import (
    CarrierFactory,
    CategoryFactory,
    DonorFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    OrderFactory,
    StorageLocationFactory,
    TransportFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db

START = "2026-03-01 09:00:00"


def reload(offer):
    return Offer.objects.get(pk=offer.pk)


def confirmations(offer):
    return list(offer.current_confirmations().order_by("pk"))


def answer_all(offer, *, skip=()):
    """Every current party confirms (except those in `skip`); the order is told each time."""
    for c in confirmations(offer):
        if c in skip:
            continue
        c.confirm(c.token)
        offer.on_confirmation(c)


# =============================== OfferLine ==================================================


def test_an_offer_line_is_saved_and_read_back():
    line = OfferLineFactory(nature="table", quantity=3, description="oak", properties={"a": 1})
    saved = OfferLine.objects.get(pk=line.pk)
    assert (saved.nature, saved.quantity, saved.description) == ("table", 3, "oak")
    assert saved.properties == {"a": 1}
    assert str(saved) == "3 x table"


def test_create_items_is_left_for_step_6():
    with pytest.raises(NotImplementedError):
        OfferLineFactory().create_items()


# ================================ Offer.add_line ============================================


def test_add_line_attaches_a_valid_line_to_the_offer():
    offer = OfferFactory()
    line = OfferLine(category=CategoryFactory(), nature="chair", quantity=4)
    offer.add_line(line)
    assert line.pk is not None
    assert list(offer.lines.all()) == [line]


def test_lines_of_different_offers_stay_apart():
    one, two = OfferFactory(), OfferFactory()
    one.add_line(OfferLine(category=CategoryFactory(), nature="chair"))
    assert one.lines.count() == 1
    assert two.lines.count() == 0


@pytest.mark.parametrize(
    "fields",
    [
        {"quantity": 0},
        {"nature": ""},
        {"nature": "   "},
        {"properties": ["not", "a", "dict"]},
    ],
)
def test_add_line_rejects_an_invalid_line_and_saves_nothing(fields):
    offer = OfferFactory()
    line = OfferLine(category=CategoryFactory(), nature="chair", quantity=1)
    for name, value in fields.items():
        setattr(line, name, value)
    with pytest.raises(ValidationError):
        offer.add_line(line)
    assert offer.lines.count() == 0


def test_add_line_needs_a_category():
    offer = OfferFactory()
    with pytest.raises(ValidationError):
        offer.add_line(OfferLine(nature="chair"))
    assert offer.lines.count() == 0


@pytest.mark.parametrize(
    "status",
    [
        OfferStatus.AWAITING_CONFIRMATION,
        OfferStatus.CONFIRMED,
        OfferStatus.RECEIVED,
        OfferStatus.REFUSED,
        OfferStatus.EXPIRED,
    ],
)
def test_lines_can_only_be_added_while_the_offer_is_in_progress(status):
    offer = OfferFactory(status=status)
    with pytest.raises(InvalidOrderState):
        offer.add_line(OfferLine(category=CategoryFactory(), nature="chair"))
    assert offer.lines.count() == 0


# ====================== is_complete / missing_fields / required_parties ==================


def test_a_new_offer_is_incomplete():
    offer = OfferFactory()
    assert offer.is_complete() is False
    assert offer.missing_fields() == ["lines", "planned_location", "transport"]


def test_an_offer_with_everything_is_complete():
    offer = complete_offer()
    assert offer.is_complete() is True
    assert offer.missing_fields() == []


def test_each_missing_piece_is_reported_alone():
    no_line = complete_offer()
    no_line.lines.all().delete()
    assert no_line.missing_fields() == ["lines"]

    no_place = complete_offer()
    no_place.planned_location = None
    assert no_place.missing_fields() == ["planned_location"]

    no_transport = complete_offer()
    no_transport.transport = None
    assert no_transport.missing_fields() == ["transport"]

    no_carrier = complete_offer()
    no_carrier.transport.carriers.clear()
    assert no_carrier.missing_fields() == ["carriers"]
    assert no_carrier.is_complete() is False


def test_required_parties_is_the_donor_alone_without_a_transport():
    assert OfferFactory().required_parties() == [PartyType.DONOR]


def test_required_parties_is_the_donor_then_one_entry_per_carrier():
    offer = complete_offer(carriers=2)
    assert offer.required_parties() == [PartyType.DONOR, PartyType.CARRIER, PartyType.CARRIER]


# ======================================= accept ==========================================


def test_accepting_an_incomplete_offer_is_refused_and_changes_nothing(gateway):
    offer = OfferFactory()
    with pytest.raises(IncompleteOffer) as error:
        offer.accept(MemberFactory(), None)
    assert error.value.missing == ["lines", "planned_location", "transport"]
    saved = reload(offer)
    assert saved.status == OfferStatus.IN_PROGRESS
    assert saved.acceptance_date is None
    assert saved.confirmations.count() == 0
    assert gateway.sent == []


def test_accepting_asks_the_donor_and_each_carrier_to_confirm(gateway):
    offer = complete_offer(carriers=2)
    with freeze_time(START):
        offer.accept(MemberFactory(), None)
        now = clock.now()
    saved = reload(offer)
    assert saved.status == OfferStatus.AWAITING_CONFIRMATION
    assert saved.acceptance_date == dt.date(2026, 3, 1)
    assert saved.expires_at == now + dt.timedelta(days=7)
    donor, *carriers = confirmations(saved)
    assert donor.party_type == PartyType.DONOR
    assert donor.party_name == offer.donor.name
    assert donor.contact == offer.donor.email
    assert [c.party_type for c in carriers] == [PartyType.CARRIER, PartyType.CARRIER]
    assert {c.party_name for c in carriers} == {c.name for c in offer.transport.carriers.all()}
    for c in (donor, *carriers):
        assert c.status == ConfirmationStatus.PENDING
        assert c.request_round == 1
        assert c.expires_at == now + dt.timedelta(days=7)


def test_accepting_emails_every_party_its_personal_link(gateway):
    offer = complete_offer(carriers=2)
    offer.accept(MemberFactory(), None)
    sent = {to: body for to, _, body in gateway.sent}
    assert len(sent) == 3
    for c in confirmations(offer):
        assert c.link in sent[c.contact]


def test_the_details_given_when_accepting_are_applied():
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    place, transport = StorageLocationFactory(), TransportFactory()
    transport.add_carrier(CarrierFactory())
    details = {
        "planned_location": place,
        "transport": transport,
        "acceptance_date": dt.date(2026, 5, 4),
    }
    offer.accept(MemberFactory(), details)
    saved = reload(offer)
    assert saved.planned_location == place
    assert saved.transport == transport
    assert saved.acceptance_date == dt.date(2026, 5, 4)
    assert saved.status == OfferStatus.AWAITING_CONFIRMATION


def test_incomplete_details_leave_the_offer_untouched():
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    place = StorageLocationFactory()
    with pytest.raises(IncompleteOffer) as error:
        offer.accept(MemberFactory(), {"planned_location": place})
    assert error.value.missing == ["transport"]
    saved = reload(offer)
    assert saved.planned_location is None  # not kept: all or nothing
    assert offer.planned_location is None  # the object in memory is restored too
    assert saved.status == OfferStatus.IN_PROGRESS


def test_unknown_details_are_rejected():
    offer = complete_offer()
    with pytest.raises(ValueError):
        offer.accept(MemberFactory(), {"colour": "red"})
    assert reload(offer).status == OfferStatus.IN_PROGRESS


def test_accepting_needs_an_active_member():
    offer = complete_offer()
    inactive = MemberFactory(is_active=False)
    for member in (inactive, None):
        with pytest.raises(PermissionDenied):
            offer.accept(member, None)
    assert reload(offer).status == OfferStatus.IN_PROGRESS


@pytest.mark.parametrize(
    "status",
    [
        OfferStatus.AWAITING_CONFIRMATION,
        OfferStatus.CONFIRMED,
        OfferStatus.RECEIVED,
        OfferStatus.REFUSED,
        OfferStatus.EXPIRED,
    ],
)
def test_only_an_offer_in_progress_can_be_accepted(status, gateway):
    offer = complete_offer(status=status)
    with pytest.raises(InvalidOrderState):
        offer.accept(MemberFactory(), None)
    assert reload(offer).status == status
    assert gateway.sent == []


def test_accepting_twice_does_not_send_the_links_twice(gateway):
    offer = complete_offer()
    offer.accept(MemberFactory(), None)
    sent = len(gateway.sent)
    with pytest.raises(InvalidOrderState):
        offer.accept(MemberFactory(), None)
    assert len(gateway.sent) == sent
    assert offer.confirmations.count() == 2


def test_a_party_without_an_email_gets_its_link_in_the_creators_panel(gateway):
    creator = MemberFactory()
    offer = complete_offer(created_by=creator, donor=DonorFactory(email=""))
    offer.accept(MemberFactory(), None)
    panel = Notification.objects.filter(recipient=creator, kind=NotificationKind.LINK_TO_DELIVER)
    assert panel.count() == 1
    assert panel.get().confirmation.party_type == PartyType.DONOR
    assert len(gateway.sent) == 1  # only the carrier had an email


def test_a_failing_email_provider_does_not_block_the_acceptance(gateway):
    gateway.fail = True
    creator = MemberFactory()
    offer = complete_offer(created_by=creator)
    offer.accept(MemberFactory(), None)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION
    panel = Notification.objects.filter(recipient=creator, kind=NotificationKind.LINK_TO_DELIVER)
    assert panel.count() == 2  # no link is lost: they are all in the panel


# ======================================== refuse =========================================


def test_refusing_an_offer_in_progress_keeps_it_as_refused(gateway):
    offer = complete_offer()
    offer.refuse(MemberFactory())
    saved = reload(offer)
    assert saved.status == OfferStatus.REFUSED
    assert Offer.objects.filter(pk=offer.pk).exists()  # kept for the statistics
    assert saved.confirmations.count() == 0
    assert gateway.sent == []


def test_refusing_needs_an_active_member():
    offer = OfferFactory()
    with pytest.raises(PermissionDenied):
        offer.refuse(MemberFactory(is_active=False))
    assert reload(offer).status == OfferStatus.IN_PROGRESS


@pytest.mark.parametrize(
    "status",
    [
        OfferStatus.AWAITING_CONFIRMATION,
        OfferStatus.CONFIRMED,
        OfferStatus.RECEIVED,
        OfferStatus.REFUSED,
        OfferStatus.EXPIRED,
    ],
)
def test_only_an_offer_in_progress_can_be_refused(status):
    offer = OfferFactory(status=status)
    with pytest.raises(InvalidOrderState):
        offer.refuse(MemberFactory())
    assert reload(offer).status == status


def test_a_refused_offer_cannot_be_accepted_afterwards():
    offer = complete_offer()
    offer.refuse(MemberFactory())
    with pytest.raises(InvalidOrderState):
        offer.accept(MemberFactory(), None)


# ============================ all_confirmed / on_confirmation ============================


def test_nothing_is_confirmed_before_the_confirmations_are_requested():
    assert OfferFactory().all_confirmed() is False


def test_the_offer_is_not_confirmed_while_a_party_has_not_answered():
    offer = complete_offer(carriers=2)
    offer.accept(MemberFactory(), None)
    donor, carrier1, _ = confirmations(offer)
    for c in (donor, carrier1):
        c.confirm(c.token)
        offer.on_confirmation(c)
    assert offer.all_confirmed() is False
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION


def test_when_every_party_confirmed_the_offer_is_confirmed():
    offer = complete_offer(carriers=2)
    offer.accept(MemberFactory(), None)
    answer_all(offer)
    assert offer.all_confirmed() is True
    assert reload(offer).status == OfferStatus.CONFIRMED


def test_a_single_party_offer_is_confirmed_by_the_donor_alone():
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    offer.planned_location = StorageLocationFactory()
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory())
    offer.transport = transport
    offer.save()
    offer.accept(MemberFactory(), None)
    donor, carrier = confirmations(offer)
    donor.confirm(donor.token)
    offer.on_confirmation(donor)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION
    carrier.confirm(carrier.token)
    offer.on_confirmation(carrier)
    assert reload(offer).status == OfferStatus.CONFIRMED


def test_on_confirmation_rejects_a_confirmation_that_is_not_confirmed():
    offer = complete_offer()
    offer.accept(MemberFactory(), None)
    donor = confirmations(offer)[0]
    with pytest.raises(ValueError):
        offer.on_confirmation(donor)  # still PENDING


def test_on_confirmation_rejects_a_confirmation_of_another_order():
    offer, other = complete_offer(), complete_offer()
    offer.accept(MemberFactory(), None)
    other.accept(MemberFactory(), None)
    foreign = confirmations(other)[0]
    foreign.confirm(foreign.token)
    with pytest.raises(ValueError):
        offer.on_confirmation(foreign)


def test_on_confirmation_needs_an_offer_waiting_for_answers():
    offer = complete_offer()
    offer.accept(MemberFactory(), None)
    answer_all(offer)  # CONFIRMED now
    with pytest.raises(InvalidOrderState):
        offer.on_confirmation(confirmations(offer)[0])


# ======================================= on_refusal ======================================


def test_a_refusal_sends_the_offer_back_to_in_progress():
    offer = complete_offer(carriers=2)
    offer.accept(MemberFactory(), None)
    donor, carrier1, carrier2 = confirmations(offer)
    donor.confirm(donor.token)
    carrier1.refuse(carrier1.token, "no vehicle available")
    offer.on_refusal(carrier1)
    assert reload(offer).status == OfferStatus.IN_PROGRESS


def test_a_refusal_cancels_the_links_not_answered_yet():
    offer = complete_offer(carriers=2)
    offer.accept(MemberFactory(), None)
    donor, carrier1, carrier2 = confirmations(offer)
    donor.confirm(donor.token)
    carrier1.refuse(carrier1.token, "no")
    offer.on_refusal(carrier1)
    states = {c.pk: Confirmation.objects.get(pk=c.pk).status for c in (donor, carrier1, carrier2)}
    assert states[donor.pk] == ConfirmationStatus.CONFIRMED  # an answer already given is kept
    assert states[carrier1.pk] == ConfirmationStatus.REFUSED
    assert states[carrier2.pk] == ConfirmationStatus.CANCELLED
    with pytest.raises(LinkCancelled):
        carrier2.confirm(carrier2.token)  # the cancelled link no longer works
    with pytest.raises(LinkCancelled):
        carrier2.refuse(carrier2.token, "too late")


def test_the_member_is_told_of_the_refusal_with_its_reason():
    creator = MemberFactory()
    offer = complete_offer(created_by=creator)
    offer.accept(MemberFactory(), None)
    donor = confirmations(offer)[0]
    donor.refuse(donor.token, "changed my mind")
    offer.on_refusal(donor)
    notice = Notification.objects.get(recipient=creator, kind=NotificationKind.REFUSAL)
    assert "changed my mind" in notice.message


def test_on_refusal_rejects_a_confirmation_that_was_not_refused():
    offer = complete_offer()
    offer.accept(MemberFactory(), None)
    donor = confirmations(offer)[0]
    with pytest.raises(ValueError):
        offer.on_refusal(donor)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION


def test_on_refusal_rejects_a_confirmation_of_another_order():
    offer, other = complete_offer(), complete_offer()
    offer.accept(MemberFactory(), None)
    other.accept(MemberFactory(), None)
    foreign = confirmations(other)[0]
    foreign.refuse(foreign.token, "no")
    with pytest.raises(ValueError):
        offer.on_refusal(foreign)


def test_on_refusal_needs_an_offer_waiting_for_answers():
    offer = complete_offer()
    offer.accept(MemberFactory(), None)
    donor = confirmations(offer)[0]
    donor.refuse(donor.token, "no")
    offer.on_refusal(donor)  # back in progress
    with pytest.raises(InvalidOrderState):
        offer.on_refusal(donor)


def test_after_a_refusal_the_offer_can_be_corrected_and_accepted_again(gateway):
    offer = complete_offer()
    offer.accept(MemberFactory(), None)
    donor, carrier = confirmations(offer)
    donor.confirm(donor.token)
    carrier.refuse(carrier.token, "wrong date")
    offer.on_refusal(carrier)
    # corrected: another transport with another carrier
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory())
    offer.accept(MemberFactory(), {"transport": transport})
    saved = reload(offer)
    assert saved.status == OfferStatus.AWAITING_CONFIRMATION
    assert saved.confirmation_round == 2
    new = confirmations(saved)
    assert len(new) == 2
    assert all(c.status == ConfirmationStatus.PENDING for c in new)
    assert saved.confirmations.count() == 4  # the first round is kept for the history


def test_the_answers_of_the_first_round_do_not_count_in_the_second():
    offer = complete_offer()
    offer.accept(MemberFactory(), None)
    donor, carrier = confirmations(offer)
    donor.confirm(donor.token)  # confirmed in round 1
    carrier.refuse(carrier.token, "no")
    offer.on_refusal(carrier)
    offer.accept(MemberFactory(), None)
    assert offer.all_confirmed() is False  # the donor must confirm again
    new_donor, new_carrier = confirmations(offer)
    new_carrier.confirm(new_carrier.token)
    offer.on_confirmation(new_carrier)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION
    new_donor.confirm(new_donor.token)
    offer.on_confirmation(new_donor)
    assert reload(offer).status == OfferStatus.CONFIRMED


# ========================================= expire ========================================


def test_seven_days_without_confirmation_expire_the_offer():
    with freeze_time(START):
        offer = complete_offer(carriers=2)
        offer.accept(MemberFactory(), None)
        donor = confirmations(offer)[0]
        donor.confirm(donor.token)
    with freeze_time("2026-03-08 09:00:00"):
        offer.expire()
    saved = reload(offer)
    assert saved.status == OfferStatus.EXPIRED
    states = [c.status for c in confirmations(saved)]
    assert states == [
        ConfirmationStatus.CONFIRMED,  # kept
        ConfirmationStatus.EXPIRED,
        ConfirmationStatus.EXPIRED,
    ]
    assert Offer.objects.filter(pk=offer.pk).exists()  # kept for the statistics


def test_the_offer_cannot_expire_before_its_seven_days_are_over():
    with freeze_time(START):
        offer = complete_offer()
        offer.accept(MemberFactory(), None)
    with freeze_time("2026-03-08 08:59:59"), pytest.raises(InvalidOrderState):
        offer.expire()
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION
    assert all(c.status == ConfirmationStatus.PENDING for c in confirmations(offer))


@pytest.mark.parametrize(
    "status",
    [
        OfferStatus.IN_PROGRESS,
        OfferStatus.CONFIRMED,
        OfferStatus.RECEIVED,
        OfferStatus.REFUSED,
        OfferStatus.EXPIRED,
    ],
)
def test_only_an_offer_waiting_for_answers_can_expire(status):
    offer = OfferFactory(status=status)
    with pytest.raises(InvalidOrderState):
        offer.expire()


def test_a_late_answer_is_refused_after_the_offer_expired():
    with freeze_time(START):
        offer = complete_offer()
        offer.accept(MemberFactory(), None)
    with freeze_time("2026-03-09 09:00:00"):
        offer.expire()
        donor = confirmations(offer)[0]
        with pytest.raises(LinkExpired):
            donor.confirm(donor.token)


def test_an_expired_offer_cannot_be_accepted_again():
    with freeze_time(START):
        offer = complete_offer()
        offer.accept(MemberFactory(), None)
    with freeze_time("2026-03-09 09:00:00"):
        offer.expire()
        with pytest.raises(InvalidOrderState):
            offer.accept(MemberFactory(), None)


# ==================================== the base Order =====================================


def test_a_plain_order_has_no_rules_of_its_own():
    order = OrderFactory()
    for call in (
        order.request_confirmations,
        order.required_parties,
        order.all_confirmed,
        order.expire,
    ):
        with pytest.raises(NotImplementedError):
            call()


def test_every_order_error_shares_one_base_class():
    assert issubclass(InvalidOrderState, OrderError)
    assert issubclass(IncompleteOffer, OrderError)


def test_an_offer_is_also_an_order_row():
    offer = OfferFactory()
    assert Order.objects.get(pk=offer.pk).offer == offer
    assert offer.created_by is not None


# ======================================= full cycles =====================================


def test_full_cycle_record_accept_confirm(gateway):
    creator = MemberFactory()
    offer = OfferFactory(created_by=creator, donor=DonorFactory(email="donor@example.tn"))
    offer.add_line(OfferLine(category=CategoryFactory(), nature="chair", quantity=4))
    offer.add_line(OfferLine(category=CategoryFactory(), nature="table", quantity=1))
    assert offer.status == OfferStatus.IN_PROGRESS
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory(email="carrier@example.tn"))
    offer.accept(
        MemberFactory(),
        {"planned_location": StorageLocationFactory(), "transport": transport},
    )
    assert {to for to, _, _ in gateway.sent} == {"donor@example.tn", "carrier@example.tn"}
    answer_all(offer)
    saved = reload(offer)
    assert saved.status == OfferStatus.CONFIRMED
    assert saved.lines.count() == 2
    assert saved.donor.email == "donor@example.tn"


def test_full_cycle_expiry_with_the_clock_moved(gateway):
    with freeze_time(START):
        offer = complete_offer()
        offer.accept(MemberFactory(), None)
    with freeze_time("2026-03-04 09:00:00"):
        donor = confirmations(offer)[0]
        donor.confirm(donor.token)
        offer.on_confirmation(donor)
    with freeze_time("2026-03-08 09:00:01"):
        offer.expire()
    assert reload(offer).status == OfferStatus.EXPIRED


# ============================== no transport needed ======================================


def offer_without_transport(**fields):
    return complete_offer(transport_needed=False, **fields)


def test_a_new_offer_needs_a_transport_by_default():
    assert OfferFactory().transport_needed is True


def test_an_offer_without_transport_is_complete_with_a_line_and_a_place():
    offer = offer_without_transport()
    assert offer.transport is None
    assert offer.is_complete() is True
    assert offer.missing_fields() == []


def test_an_offer_without_transport_still_needs_a_line_and_a_place():
    offer = OfferFactory(transport_needed=False)
    assert offer.missing_fields() == ["lines", "planned_location"]


def test_only_the_donor_must_confirm_when_no_transport_is_needed(gateway):
    offer = offer_without_transport()
    assert offer.required_parties() == [PartyType.DONOR]
    offer.accept(MemberFactory(), None)
    (donor,) = confirmations(offer)
    assert donor.party_type == PartyType.DONOR
    assert [to for to, _, _ in gateway.sent] == [offer.donor.email]
    donor.confirm(donor.token)
    offer.on_confirmation(donor)
    assert reload(offer).status == OfferStatus.CONFIRMED


def test_accepting_with_no_transport_needed_in_the_details():
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    offer.accept(
        MemberFactory(),
        {"planned_location": StorageLocationFactory(), "transport_needed": False},
    )
    saved = reload(offer)
    assert saved.transport_needed is False
    assert saved.status == OfferStatus.AWAITING_CONFIRMATION
    assert saved.confirmations.count() == 1


def test_choosing_no_transport_drops_a_transport_set_before():
    offer = complete_offer(carriers=2)
    offer.accept(MemberFactory(), {"transport_needed": False})
    saved = reload(offer)
    assert saved.transport is None
    assert [c.party_type for c in confirmations(saved)] == [PartyType.DONOR]


def test_a_transport_cannot_be_given_when_none_is_needed():
    offer = offer_without_transport()
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory())
    with pytest.raises(ValueError):
        offer.accept(MemberFactory(), {"transport": transport})
    saved = reload(offer)
    assert saved.status == OfferStatus.IN_PROGRESS
    assert saved.transport is None
    assert saved.confirmations.count() == 0


def test_a_failed_accept_restores_the_transport_needed_flag():
    offer = OfferFactory()  # no line, no place: incomplete
    with pytest.raises(IncompleteOffer):
        offer.accept(MemberFactory(), {"transport_needed": False})
    assert offer.transport_needed is True
    assert reload(offer).transport_needed is True


def test_asking_for_a_transport_again_needs_a_carrier_again():
    offer = offer_without_transport()
    with pytest.raises(IncompleteOffer) as error:
        offer.accept(MemberFactory(), {"transport_needed": True})
    assert error.value.missing == ["transport"]


def test_a_refusal_of_a_no_transport_offer_goes_back_to_in_progress():
    offer = offer_without_transport()
    offer.accept(MemberFactory(), None)
    (donor,) = confirmations(offer)
    donor.refuse(donor.token, "I will bring it next month")
    offer.on_refusal(donor)
    assert reload(offer).status == OfferStatus.IN_PROGRESS


def test_the_donor_of_a_no_transport_offer_can_let_it_expire():
    with freeze_time(START):
        offer = offer_without_transport()
        offer.accept(MemberFactory(), None)
    with freeze_time("2026-03-08 09:00:00"):
        offer.expire()
    assert reload(offer).status == OfferStatus.EXPIRED
