"""Step 5: OfferService and ConfirmationService (sequence diagrams 1 and 2)."""

import datetime as dt

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from freezegun import freeze_time

from app import clock
from app.enums import ConfirmationStatus, NotificationKind, OfferDecision, OfferStatus, PartyType
from app.exceptions import (
    AlreadyAnswered,
    IncompleteOffer,
    InvalidOrderState,
    InvalidReason,
    InvalidToken,
    LinkCancelled,
    LinkExpired,
)
from app.models import Confirmation, Donor, Notification, Offer, OfferLine
from app.services import ConfirmationService, OfferService
from tests.factories import (
    CarrierFactory,
    CategoryFactory,
    DonorFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    StorageLocationFactory,
    TransportFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db

START = "2026-03-01 09:00:00"
offers = OfferService()
links = ConfirmationService()


def reload(offer):
    return Offer.objects.get(pk=offer.pk)


def donor_data(**fields):
    return {"name": "Ali Ben Salah", "phone": "22 111 222", "address": "Sfax", **fields}


def line_data(**fields):
    return {"category": CategoryFactory(), "nature": "chair", "quantity": 4, **fields}


def pending(offer):
    return list(offer.current_confirmations().order_by("pk"))


# ============================== OfferService.create_offer ================================


def test_create_offer_records_the_offer_donor_and_lines():
    member = MemberFactory()
    offer = offers.create_offer(
        member,
        donor_data(email="ali@example.tn"),
        [line_data(), line_data(nature="table", quantity=1, description="oak")],
    )
    saved = reload(offer)
    assert saved.status == OfferStatus.IN_PROGRESS
    assert saved.created_by == member
    assert saved.reception_date == clock.today()
    assert saved.transport_needed is True
    assert (saved.donor.name, saved.donor.phone, saved.donor.email) == (
        "Ali Ben Salah",
        "22 111 222",
        "ali@example.tn",
    )
    assert [(ln.nature, ln.quantity) for ln in saved.lines.order_by("pk")] == [
        ("chair", 4),
        ("table", 1),
    ]
    assert saved.confirmations.count() == 0


def test_create_offer_can_say_that_no_transport_is_needed():
    offer = offers.create_offer(
        MemberFactory(), donor_data(), [line_data()], transport_needed=False
    )
    assert reload(offer).transport_needed is False


def test_an_existing_donor_is_found_by_phone_and_reused():
    existing = DonorFactory(name="Ali", phone="22 111 222", address="", email="")
    offer = offers.create_offer(
        MemberFactory(),
        donor_data(name="Someone Else", email="ali@example.tn", address="Sfax"),
        [line_data()],
    )
    assert offer.donor == existing
    assert Donor.objects.count() == 1
    existing.refresh_from_db()
    assert existing.name == "Ali"  # never overwritten
    assert (existing.address, existing.email) == ("Sfax", "ali@example.tn")  # blanks filled


def test_an_existing_donors_details_are_not_overwritten():
    existing = DonorFactory(phone="22 111 222", address="Tunis", email="old@example.tn")
    offers.create_offer(
        MemberFactory(), donor_data(address="Sfax", email="new@example.tn"), [line_data()]
    )
    existing.refresh_from_db()
    assert (existing.address, existing.email) == ("Tunis", "old@example.tn")


def test_a_new_phone_creates_a_new_donor():
    DonorFactory(phone="11 111 111")
    offers.create_offer(MemberFactory(), donor_data(phone="22 111 222"), [line_data()])
    assert Donor.objects.count() == 2


def test_the_same_donor_can_make_several_offers():
    member = MemberFactory()
    one = offers.create_offer(member, donor_data(), [line_data()])
    two = offers.create_offer(member, donor_data(), [line_data()])
    assert one.donor == two.donor
    assert Offer.objects.count() == 2


def test_an_invalid_line_saves_nothing_not_even_the_new_donor():
    with pytest.raises(ValidationError):
        offers.create_offer(
            MemberFactory(), donor_data(), [line_data(), line_data(quantity=0, nature="bad")]
        )
    assert Offer.objects.count() == 0
    assert OfferLine.objects.count() == 0
    assert Donor.objects.count() == 0


def test_an_offer_needs_at_least_one_line():
    with pytest.raises(ValidationError):
        offers.create_offer(MemberFactory(), donor_data(), [])
    assert Offer.objects.count() == 0
    assert Donor.objects.count() == 0


@pytest.mark.parametrize(
    "bad", [{"name": ""}, {"name": "  "}, {"phone": ""}, {"phone": " "}, {"email": "not-an-email"}]
)
def test_the_donor_needs_a_name_a_phone_and_a_valid_email_if_given(bad):
    with pytest.raises(ValidationError):
        offers.create_offer(MemberFactory(), donor_data(**bad), [line_data()])
    assert Offer.objects.count() == 0
    assert Donor.objects.count() == 0


def test_unknown_donor_or_line_fields_are_rejected():
    with pytest.raises(ValueError):
        offers.create_offer(MemberFactory(), donor_data(age=40), [line_data()])
    with pytest.raises(ValueError):
        offers.create_offer(MemberFactory(), donor_data(), [line_data(colour="red")])
    assert Offer.objects.count() == 0


def test_creating_an_offer_needs_an_active_member():
    for member in (MemberFactory(is_active=False), None):
        with pytest.raises(PermissionDenied):
            offers.create_offer(member, donor_data(), [line_data()])
    assert Offer.objects.count() == 0


# ================================ OfferService.decide ====================================


def test_deciding_no_refuses_the_offer_and_keeps_it():
    offer = complete_offer()
    result = offers.decide(MemberFactory(), offer.pk, OfferDecision.REFUSE)
    assert result.status == OfferStatus.REFUSED
    assert reload(offer).status == OfferStatus.REFUSED
    assert reload(offer).confirmations.count() == 0


def test_deciding_en_cours_changes_nothing():
    offer = complete_offer()
    result = offers.decide(MemberFactory(), offer.pk, OfferDecision.PENDING)
    assert result.status == OfferStatus.IN_PROGRESS
    assert reload(offer).confirmations.count() == 0
    # and the member can still decide later
    offers.decide(MemberFactory(), offer.pk, OfferDecision.REFUSE)
    assert reload(offer).status == OfferStatus.REFUSED


def test_deciding_yes_on_a_complete_offer_asks_the_parties_to_confirm(gateway):
    offer = complete_offer(carriers=2)
    result = offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    assert result.status == OfferStatus.AWAITING_CONFIRMATION
    assert [c.party_type for c in pending(reload(offer))] == [
        PartyType.DONOR,
        PartyType.CARRIER,
        PartyType.CARRIER,
    ]
    assert len(gateway.sent) == 3


def test_deciding_yes_with_the_acceptance_details():
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory())
    place = StorageLocationFactory()
    offers.decide(
        MemberFactory(),
        offer.pk,
        OfferDecision.ACCEPT,
        {"planned_location": place, "transport": transport, "acceptance_date": dt.date(2026, 4, 1)},
    )
    saved = reload(offer)
    assert (saved.planned_location, saved.transport) == (place, transport)
    assert saved.acceptance_date == dt.date(2026, 4, 1)
    assert saved.status == OfferStatus.AWAITING_CONFIRMATION


def test_deciding_yes_on_an_incomplete_offer_lists_what_is_missing_and_keeps_it_in_progress(
    gateway,
):
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    with pytest.raises(IncompleteOffer) as error:
        offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    assert error.value.missing == ["planned_location", "transport"]
    assert reload(offer).status == OfferStatus.IN_PROGRESS
    assert gateway.sent == []


def test_an_offer_completed_later_can_then_be_accepted():
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    with pytest.raises(IncompleteOffer):
        offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    offer.planned_location = StorageLocationFactory()
    offer.transport_needed = False
    offer.save()
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION


def test_deciding_with_an_unknown_decision_is_rejected():
    offer = complete_offer()
    with pytest.raises(ValueError):
        offers.decide(MemberFactory(), offer.pk, "maybe")
    assert reload(offer).status == OfferStatus.IN_PROGRESS


def test_deciding_on_an_unknown_offer_fails():
    with pytest.raises(Offer.DoesNotExist):
        offers.decide(MemberFactory(), 999999, OfferDecision.REFUSE)


def test_deciding_needs_an_active_member():
    offer = complete_offer()
    for decision in OfferDecision.values:
        with pytest.raises(PermissionDenied):
            offers.decide(MemberFactory(is_active=False), offer.pk, decision)
    assert reload(offer).status == OfferStatus.IN_PROGRESS


def test_an_offer_already_waiting_for_answers_cannot_be_decided_again():
    offer = complete_offer()
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    for decision in (OfferDecision.ACCEPT, OfferDecision.REFUSE):
        with pytest.raises(InvalidOrderState):
            offers.decide(MemberFactory(), offer.pk, decision)


# ======================= ConfirmationService.request_confirmations =======================


def test_request_confirmations_asks_the_parties_of_a_complete_offer(gateway):
    offer = complete_offer()
    links.request_confirmations(offer)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION
    assert len(gateway.sent) == 2


def test_request_confirmations_works_from_a_plain_order_row_too():
    offer = complete_offer()
    from app.models import Order

    links.request_confirmations(Order.objects.get(pk=offer.pk))
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION


def test_request_confirmations_refuses_an_incomplete_offer(gateway):
    offer = OfferFactory()
    with pytest.raises(IncompleteOffer):
        links.request_confirmations(offer)
    assert gateway.sent == []


# ============================== ConfirmationService.load =================================


def accepted_offer(**kwargs):
    offer = complete_offer(**kwargs)
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    return reload(offer)


def test_load_returns_the_confirmation_of_a_valid_link_with_its_order():
    offer = accepted_offer()
    donor = pending(offer)[0]
    loaded = links.load(donor.token)
    assert loaded == donor
    assert loaded.order.specific() == offer


@pytest.mark.parametrize("bad", ["unknown-token", "", None, 123])
def test_load_rejects_an_unknown_or_empty_token(bad):
    with pytest.raises(InvalidToken):
        links.load(bad)


def test_load_rejects_a_link_older_than_seven_days_and_expires_it():
    with freeze_time(START):
        offer = accepted_offer()
        donor = pending(offer)[0]
    with freeze_time("2026-03-08 09:00:00"), pytest.raises(LinkExpired):
        links.load(donor.token)
    assert Confirmation.objects.get(pk=donor.pk).status == ConfirmationStatus.EXPIRED


def test_load_accepts_a_link_on_the_last_valid_day():
    with freeze_time(START):
        offer = accepted_offer()
        donor = pending(offer)[0]
    with freeze_time("2026-03-08 08:59:59"):
        assert links.load(donor.token) == donor


def test_load_rejects_an_answered_link():
    offer = accepted_offer()
    donor = pending(offer)[0]
    links.confirm(donor.token)
    with pytest.raises(AlreadyAnswered):
        links.load(donor.token)


def test_load_rejects_a_cancelled_link():
    offer = accepted_offer(carriers=2)
    donor, carrier1, carrier2 = pending(offer)
    links.refuse(carrier1.token, "no")
    with pytest.raises(LinkCancelled):
        links.load(carrier2.token)


# =============================== ConfirmationService.confirm =============================


def test_a_party_confirming_alone_does_not_confirm_the_order():
    offer = accepted_offer()
    donor, _ = pending(offer)
    order = links.confirm(donor.token)
    assert order.status == OfferStatus.AWAITING_CONFIRMATION
    assert Confirmation.objects.get(pk=donor.pk).status == ConfirmationStatus.CONFIRMED
    assert not Notification.objects.filter(kind=NotificationKind.ORDER_CONFIRMED).exists()


def test_when_the_last_party_confirms_the_order_is_confirmed_and_the_member_is_told(gateway):
    creator = MemberFactory(email="boss@example.tn")
    offer = accepted_offer(created_by=creator)
    donor, carrier = pending(offer)
    gateway.sent.clear()
    links.confirm(donor.token)
    order = links.confirm(carrier.token)
    assert order.status == OfferStatus.CONFIRMED
    assert reload(offer).status == OfferStatus.CONFIRMED
    notice = Notification.objects.get(recipient=creator, kind=NotificationKind.ORDER_CONFIRMED)
    assert offer.reference in notice.title
    assert [to for to, _, _ in gateway.sent] == ["boss@example.tn"]


def test_the_order_confirms_whatever_the_order_of_the_answers():
    offer = accepted_offer(carriers=2)
    donor, c1, c2 = pending(offer)
    for conf in (c2, donor, c1):
        order = links.confirm(conf.token)
    assert order.status == OfferStatus.CONFIRMED


def test_the_member_is_told_only_once_the_order_is_confirmed():
    offer = accepted_offer(carriers=2, created_by=(creator := MemberFactory()))
    for conf in pending(offer):
        links.confirm(conf.token)
    assert Notification.objects.filter(recipient=creator).count() == 1


def test_a_token_works_once():
    offer = accepted_offer()
    donor = pending(offer)[0]
    links.confirm(donor.token)
    with pytest.raises(AlreadyAnswered):
        links.confirm(donor.token)
    with pytest.raises(AlreadyAnswered):
        links.refuse(donor.token, "changed my mind")


def test_confirming_with_a_wrong_token_changes_nothing():
    offer = accepted_offer()
    with pytest.raises(InvalidToken):
        links.confirm("wrong")
    assert all(c.status == ConfirmationStatus.PENDING for c in pending(offer))


def test_confirming_after_seven_days_is_refused():
    with freeze_time(START):
        offer = accepted_offer()
        donor = pending(offer)[0]
    with freeze_time("2026-03-09 09:00:00"), pytest.raises(LinkExpired):
        links.confirm(donor.token)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION  # until the daily check


def test_confirming_works_for_an_offer_without_transport():
    offer = accepted_offer(transport_needed=False)
    (donor,) = pending(offer)
    assert links.confirm(donor.token).status == OfferStatus.CONFIRMED


# ============================== ConfirmationService.refuse ===============================


def test_a_refusal_sends_the_offer_back_and_cancels_the_other_links():
    creator = MemberFactory()
    offer = accepted_offer(carriers=2, created_by=creator)
    donor, c1, c2 = pending(offer)
    links.confirm(donor.token)
    order = links.refuse(c1.token, "no vehicle available")
    assert order.status == OfferStatus.IN_PROGRESS
    statuses = {c.pk: Confirmation.objects.get(pk=c.pk).status for c in (donor, c1, c2)}
    assert statuses == {
        donor.pk: ConfirmationStatus.CONFIRMED,
        c1.pk: ConfirmationStatus.REFUSED,
        c2.pk: ConfirmationStatus.CANCELLED,
    }
    notice = Notification.objects.get(recipient=creator, kind=NotificationKind.REFUSAL)
    assert "no vehicle available" in notice.message


def test_a_refusal_emails_the_member_with_the_reason(gateway):
    creator = MemberFactory(email="boss@example.tn")
    offer = accepted_offer(created_by=creator)
    donor = pending(offer)[0]
    gateway.sent.clear()
    links.refuse(donor.token, "I will be away")
    (to, _, body) = gateway.sent[0]
    assert to == "boss@example.tn"
    assert "I will be away" in body


def test_a_refusal_needs_a_reason_and_changes_nothing_without_it():
    offer = accepted_offer()
    donor = pending(offer)[0]
    with pytest.raises(InvalidReason):
        links.refuse(donor.token, "  ")
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION
    assert Confirmation.objects.get(pk=donor.pk).status == ConfirmationStatus.PENDING


def test_refusing_with_a_wrong_token_or_after_expiry_is_rejected():
    with freeze_time(START):
        offer = accepted_offer()
        donor = pending(offer)[0]
    with pytest.raises(InvalidToken):
        links.refuse("wrong", "reason")
    with freeze_time("2026-03-09 09:00:00"), pytest.raises(LinkExpired):
        links.refuse(donor.token, "reason")


def test_a_refused_offer_can_be_corrected_and_accepted_again_then_confirmed():
    offer = accepted_offer()
    donor, carrier = pending(offer)
    links.confirm(donor.token)
    links.refuse(carrier.token, "wrong date")
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory())
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT, {"transport": transport})
    new_donor, new_carrier = pending(reload(offer))
    links.confirm(new_carrier.token)
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION  # the donor must answer again
    assert links.confirm(new_donor.token).status == OfferStatus.CONFIRMED


# ============================ ConfirmationService.check_expired ==========================


def test_the_daily_check_expires_only_the_offers_that_are_seven_days_old():
    with freeze_time("2026-03-01 09:00:00"):
        old = accepted_offer()
    with freeze_time("2026-03-04 09:00:00"):
        recent = accepted_offer()
    with freeze_time("2026-03-08 09:00:00"):
        expired = links.check_expired()
    assert expired == [old]
    assert reload(old).status == OfferStatus.EXPIRED
    assert reload(recent).status == OfferStatus.AWAITING_CONFIRMATION
    assert all(c.status == ConfirmationStatus.PENDING for c in pending(recent))


def test_an_offer_one_second_short_of_seven_days_is_left_alone():
    with freeze_time("2026-03-01 09:00:00"):
        offer = accepted_offer()
    with freeze_time("2026-03-08 08:59:59"):
        assert links.check_expired() == []
    assert reload(offer).status == OfferStatus.AWAITING_CONFIRMATION


def test_the_daily_check_expires_the_pending_links_and_keeps_the_answers_given():
    with freeze_time("2026-03-01 09:00:00"):
        offer = accepted_offer(carriers=2)
        donor, c1, c2 = pending(offer)
    with freeze_time("2026-03-03 09:00:00"):
        links.confirm(donor.token)
    with freeze_time("2026-03-09 09:00:00"):
        links.check_expired()
    assert [Confirmation.objects.get(pk=c.pk).status for c in (donor, c1, c2)] == [
        ConfirmationStatus.CONFIRMED,
        ConfirmationStatus.EXPIRED,
        ConfirmationStatus.EXPIRED,
    ]


def test_the_daily_check_ignores_offers_that_are_not_waiting_for_answers():
    with freeze_time("2026-03-01 09:00:00"):
        in_progress = complete_offer()
        refused = complete_offer()
        refused.refuse(MemberFactory())
        confirmed = accepted_offer()
        for conf in pending(confirmed):
            links.confirm(conf.token)
    with freeze_time("2026-04-01 09:00:00"):
        assert links.check_expired() == []
    assert reload(in_progress).status == OfferStatus.IN_PROGRESS
    assert reload(refused).status == OfferStatus.REFUSED
    assert reload(confirmed).status == OfferStatus.CONFIRMED


def test_the_daily_check_ignores_an_offer_sent_back_after_a_refusal():
    with freeze_time("2026-03-01 09:00:00"):
        offer = accepted_offer()
        links.refuse(pending(offer)[0].token, "no")
    with freeze_time("2026-03-20 09:00:00"):
        assert links.check_expired() == []
    assert reload(offer).status == OfferStatus.IN_PROGRESS


def test_running_the_daily_check_twice_expires_nothing_more():
    with freeze_time("2026-03-01 09:00:00"):
        accepted_offer()
    with freeze_time("2026-03-09 09:00:00"):
        assert len(links.check_expired()) == 1
        assert links.check_expired() == []


def test_the_daily_check_expires_every_overdue_offer():
    with freeze_time("2026-03-01 09:00:00"):
        offers_sent = [accepted_offer() for _ in range(3)]
    with freeze_time("2026-03-09 09:00:00"):
        expired = links.check_expired()
    assert set(expired) == set(offers_sent)
    assert all(reload(o).status == OfferStatus.EXPIRED for o in offers_sent)


def test_an_expired_offer_is_kept_in_the_database_for_the_statistics():
    with freeze_time("2026-03-01 09:00:00"):
        offer = accepted_offer()
    with freeze_time("2026-03-09 09:00:00"):
        links.check_expired()
    assert Offer.objects.filter(pk=offer.pk, status=OfferStatus.EXPIRED).exists()
    assert offer.lines.count() == 1
    assert reload(offer).confirmations.count() == 2


def test_after_the_check_a_late_answer_is_refused():
    with freeze_time("2026-03-01 09:00:00"):
        offer = accepted_offer()
        donor = pending(offer)[0]
    with freeze_time("2026-03-09 09:00:00"):
        links.check_expired()
        with pytest.raises(LinkExpired):
            links.confirm(donor.token)


def test_an_expired_offer_cannot_be_decided_again():
    with freeze_time("2026-03-01 09:00:00"):
        offer = accepted_offer()
    with freeze_time("2026-03-09 09:00:00"):
        links.check_expired()
        with pytest.raises(InvalidOrderState):
            offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)


def test_one_failing_order_does_not_stop_the_others(monkeypatch):
    from app.exceptions import OrderError

    with freeze_time("2026-03-01 09:00:00"):
        first, second = accepted_offer(), accepted_offer()
    real_expire = Offer.expire

    def flaky(self):
        if self.pk == first.pk:
            raise OrderError("boom")
        return real_expire(self)

    monkeypatch.setattr(Offer, "expire", flaky)
    with freeze_time("2026-03-09 09:00:00"):
        expired = links.check_expired()
    assert expired == [second]
    assert reload(first).status == OfferStatus.AWAITING_CONFIRMATION
    assert reload(second).status == OfferStatus.EXPIRED
