"""Step 6 (follow-up): every offer has a reference like "O-2026-015", for traceability."""

import datetime as dt
import re
import threading

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, connections, transaction
from freezegun import freeze_time

from app.enums import NotificationKind, OfferDecision
from app.models import HistoryEvent, Notification, Offer, Order, ReferenceCounter
from app.services import ConfirmationService, OfferService
from tests.factories import (
    CategoryFactory,
    ConfirmationFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    OrderFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db

offers = OfferService()
links = ConfirmationService()
FORMAT = re.compile(r"^O-\d{4}-\d{3,}$")


def an_offer(**fields):
    return OfferFactory(**fields)


# ===================================== the reference =====================================


def test_a_new_offer_gets_a_reference_of_the_form_o_year_number():
    with freeze_time("2026-03-02 09:00:00"):
        offer = an_offer()
    assert FORMAT.match(offer.reference)
    assert offer.reference == "O-2026-001"
    assert Offer.objects.get(pk=offer.pk).reference == "O-2026-001"


def test_offers_are_numbered_one_after_the_other():
    with freeze_time("2026-03-02 09:00:00"):
        refs = [an_offer().reference for _ in range(3)]
    assert refs == ["O-2026-001", "O-2026-002", "O-2026-003"]


def test_the_year_is_the_year_of_the_reception_date():
    offer = an_offer(reception_date=dt.date(2027, 1, 5))
    assert offer.reference == "O-2027-001"


def test_each_year_has_its_own_numbering():
    a = an_offer(reception_date=dt.date(2026, 12, 31))
    b = an_offer(reception_date=dt.date(2027, 1, 1))
    c = an_offer(reception_date=dt.date(2026, 6, 1))
    assert [a.reference, b.reference, c.reference] == ["O-2026-001", "O-2027-001", "O-2026-002"]


def test_the_number_has_three_digits_and_more_when_needed():
    ReferenceCounter.objects.update_or_create(name="offer-2026", defaults={"last_value": 14})
    assert an_offer(reception_date=dt.date(2026, 5, 1)).reference == "O-2026-015"
    ReferenceCounter.objects.update_or_create(name="offer-2026", defaults={"last_value": 999})
    assert an_offer(reception_date=dt.date(2026, 5, 1)).reference == "O-2026-1000"


def test_a_reception_date_given_as_text_works():
    offer = an_offer(reception_date="2028-02-03")
    assert offer.reference == "O-2028-001"


def test_many_offers_all_have_different_references():
    refs = [an_offer().reference for _ in range(60)]
    assert len(set(refs)) == 60


def test_a_reference_given_by_hand_is_replaced():
    offer = an_offer(reference="O-1999-123", reception_date=dt.date(2026, 5, 1))
    assert offer.reference == "O-2026-001"


def test_an_offer_that_could_not_be_saved_does_not_use_up_a_number():
    # no donor: the insert fails, inside the transaction that also took the number
    with pytest.raises(IntegrityError), transaction.atomic():
        Offer.objects.create(created_by=MemberFactory(), reception_date=dt.date(2026, 5, 1))
    assert an_offer(reception_date=dt.date(2026, 5, 1)).reference == "O-2026-001"


def test_a_failed_creation_through_the_service_does_not_use_up_a_number():
    member = MemberFactory()
    data = {"name": "Ali", "phone": "22 111 222"}
    with pytest.raises(ValidationError):
        offers.create_offer(
            member, data, [{"category": CategoryFactory(), "nature": "bad", "quantity": 0}]
        )
    offer = offers.create_offer(member, data, [{"category": CategoryFactory(), "nature": "ok"}])
    assert offer.reference.endswith("-001")


# ================================ the reference never changes ============================


def test_the_reference_stays_the_same_through_the_whole_life_of_the_offer():
    with freeze_time("2026-03-02 09:00:00"):
        offer = complete_offer()
        reference = offer.reference
        offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
        for conf in Offer.objects.get(pk=offer.pk).current_confirmations().order_by("pk"):
            links.confirm(conf.token)
    assert Offer.objects.get(pk=offer.pk).reference == reference


def test_the_reference_of_an_existing_offer_cannot_be_changed():
    offer = an_offer()
    original = offer.reference
    offer.reference = "O-2026-999"
    with pytest.raises(ValueError):
        offer.save()
    assert offer.reference == original  # the object is put back too
    assert Offer.objects.get(pk=offer.pk).reference == original


def test_saving_an_offer_again_keeps_its_reference_and_counts_nothing():
    offer = an_offer(reception_date=dt.date(2026, 7, 1))
    original = offer.reference
    offer.reception_date = dt.date(2030, 1, 1)  # even a changed date does not renumber it
    offer.save()
    assert Offer.objects.get(pk=offer.pk).reference == original
    assert an_offer(reception_date=dt.date(2026, 7, 1)).reference == "O-2026-002"


# ===================================== finding an offer ==================================


def test_an_offer_is_found_by_its_reference():
    offer = an_offer()
    assert offers.get_offer(offer.reference) == offer


def test_an_unknown_reference_is_not_found():
    with pytest.raises(Offer.DoesNotExist):
        offers.get_offer("O-2026-999")


def test_create_offer_returns_an_offer_with_its_reference():
    offer = offers.create_offer(
        MemberFactory(),
        {"name": "Ali", "phone": "22 111 222"},
        [{"category": CategoryFactory(), "nature": "chair", "quantity": 4}],
    )
    assert FORMAT.match(offer.reference)
    assert offers.get_offer(offer.reference) == offer
    assert str(offer) == f"Offer {offer.reference} (IN_PROGRESS)"


# ================================ the reference in messages ==============================


def test_an_offer_is_named_by_its_reference_and_a_plain_order_by_its_number():
    offer = an_offer()
    order = OrderFactory()
    assert offer.label == offer.reference
    assert order.label == f"#{order.pk}"
    assert Order.objects.get(pk=offer.pk).specific().label == offer.reference


@pytest.mark.parametrize(("language", "expected"), [("en", "refused order"), ("fr", "la commande")])
def test_the_refusal_notice_names_the_offer_by_its_reference(language, expected, settings):
    settings.NOTIFICATION_LANGUAGE = language
    offer = complete_offer()
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    donor = Offer.objects.get(pk=offer.pk).current_confirmations().order_by("pk").first()
    links.refuse(donor.token, "no")
    notice = Notification.objects.get(kind=NotificationKind.REFUSAL)
    assert offer.reference in notice.message
    assert expected in notice.message


def test_the_order_confirmed_notice_names_the_offer_by_its_reference():
    offer = complete_offer(transport_needed=False)
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    (donor,) = Offer.objects.get(pk=offer.pk).current_confirmations()
    links.confirm(donor.token)
    notice = Notification.objects.get(kind=NotificationKind.ORDER_CONFIRMED)
    assert offer.reference in notice.title
    assert offer.reference in notice.message


def test_a_refusal_on_a_plain_order_still_uses_its_number():
    conf = ConfirmationFactory()
    conf.refuse(conf.token, "no")
    assert f"#{conf.order_id}" in Notification.objects.get().message


# ========================== traceability from the items back to the offer ================


def test_an_item_can_be_traced_back_to_its_offer_by_reference():
    offer = complete_offer(carriers=1)
    offer.lines.all().delete()
    OfferLineFactory(offer=offer, nature="chair", quantity=2)
    offers.decide(MemberFactory(), offer.pk, OfferDecision.ACCEPT)
    offer = Offer.objects.get(pk=offer.pk)
    for conf in offer.current_confirmations().order_by("pk"):
        links.confirm(conf.token)
    carrier = offer.current_confirmations().filter(party_type="CARRIER").get()
    items = links.confirm_delivery(carrier.token)
    for item in items:
        assert item.line.offer.reference == offer.reference
        entered = HistoryEvent.objects.get(item=item, event_type="ENTERED_STOCK")
        assert offer.reference in entered.description


# ======================================= concurrency =====================================


@pytest.mark.django_db(transaction=True)
def test_simultaneous_offers_never_get_the_same_reference():
    if not connection.features.has_select_for_update:
        pytest.skip("needs row locks (MySQL or PostgreSQL); SQLite runs one writer at a time")
    ReferenceCounter.objects.get_or_create(name="offer-2026")  # the first offer of the year
    results, errors = [], []
    barrier = threading.Barrier(8)

    def worker():
        try:
            barrier.wait()
            for _ in range(10):
                results.append(Offer.generate_reference(2026))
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
    assert len(results) == len(set(results)) == 80
