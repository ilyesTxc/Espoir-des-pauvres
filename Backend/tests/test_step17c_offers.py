"""Step 17c: the team decisions of 2026-11-29 on the offers (docs/code-review.md).

- CR-07 the offers list shows every offer with a filter (default: to process); an offer is corrected
  (its fields and its lines) only while it is IN_PROGRESS, before its acceptance;
- CR-08 the reception shuttle sheet of an offer (A4 PDF);
- CR-11 the dates: the acceptance date is not before the date of the offer; the transport of a
  direct gift is not before its request date.
"""

import datetime as dt

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import Client
from django.urls import reverse
from freezegun import freeze_time

from app.enums import OfferDecision, OfferStatus, RedistributionDestination
from app.exceptions import InvalidOrderState
from app.models import Donor, Item, Offer, OfferLine, Redistribution
from app.services import OfferService, RedistributionService, TransportService
from app.services.offer_service import NOT_CORRECTABLE, OFFER_FILTERS
from tests.factories import (
    BeneficiaryFactory,
    CarrierFactory,
    CategoryFactory,
    DonorFactory,
    ItemFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    RequesterFactory,
    StorageLocationFactory,
    complete_offer,
)
from tests.test_step09_web_base import HttpsClient
from tests.test_step11_pdf import assert_is_a4_pdf, text_of

pytestmark = pytest.mark.django_db
DAY = dt.date(2026, 3, 2)


def html(response) -> str:
    return response.content.decode()


def messages_of(response):
    return [str(m) for m in response.context["messages"]]


@pytest.fixture
def member():
    return MemberFactory(username="sami")


@pytest.fixture
def browser(member):
    client = HttpsClient()
    client.force_login(member)
    return client


def offer_with_status(status, **fields):
    offer = OfferFactory(**fields)
    OfferLineFactory(offer=offer)
    Offer.objects.filter(pk=offer.pk).update(status=status)
    return Offer.objects.get(pk=offer.pk)


# =================================== access: logged-in members ===============================

NEW_PAGES = [
    ("offer_edit", {"reference": "O-2026-001"}),
    ("offer_line_edit", {"reference": "O-2026-001", "pk": 1}),
    ("offer_line_delete", {"reference": "O-2026-001", "pk": 1}),
    ("offer_reception_pdf", {"reference": "O-2026-001"}),
]


@pytest.mark.parametrize(("name", "kwargs"), NEW_PAGES)
def test_every_new_page_refuses_an_anonymous_visitor(name, kwargs):
    OfferFactory()
    client = HttpsClient()
    for method in (client.get, client.post):
        response = method(reverse(name, kwargs=kwargs))
        assert response.status_code in (302, 405)
        if response.status_code == 302:
            assert response["Location"].startswith(reverse("login"))


def test_the_list_refuses_an_anonymous_visitor():
    response = HttpsClient().get(reverse("offers"), {"status": "all"})
    assert response.status_code == 302


def test_the_correction_forms_need_the_csrf_token(member):
    offer = complete_offer()
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(member)
    url = reverse("offer_edit", args=[offer.reference])
    response = strict.post(url, {"name": "X", "phone": "1"}, secure=True)
    assert response.status_code == 403


def test_the_services_refuse_a_visitor():
    offer = complete_offer()
    service = OfferService()
    with pytest.raises(PermissionDenied):
        service.correct_offer(None, offer.reference, {}, reception_date=DAY, transport_needed=True)
    with pytest.raises(PermissionDenied):
        service.correct_line(None, offer.reference, offer.lines.get().pk, {"nature": "x"})
    with pytest.raises(PermissionDenied):
        service.remove_line(None, offer.reference, offer.lines.get().pk)


# ========================================= CR-07 the list ====================================


@pytest.fixture
def every_status():
    return {status: offer_with_status(status) for status in OfferStatus.values}


def test_the_list_shows_the_offers_to_process_by_default(browser, every_status):
    response = browser.get(reverse("offers"))
    shown = set(response.context["offers"])
    expected = {OfferStatus.IN_PROGRESS, OfferStatus.AWAITING_CONFIRMATION, OfferStatus.CONFIRMED}
    assert shown == {every_status[s] for s in expected}
    assert "Offers to process" in html(response)


def test_the_list_shows_every_offer(browser, every_status):
    response = browser.get(reverse("offers"), {"status": "all"})
    assert set(response.context["offers"]) == set(every_status.values())


@pytest.mark.parametrize("status", OfferStatus.values)
def test_the_list_filters_one_state(browser, every_status, status):
    response = browser.get(reverse("offers"), {"status": status})
    assert list(response.context["offers"]) == [every_status[status]]


def test_the_filter_offers_every_choice(browser):
    page = html(browser.get(reverse("offers")))
    for key in OFFER_FILTERS:
        assert f'value="{key}"' in page
    assert "All offers" in page
    assert "Refused" in page


def test_an_unknown_filter_shows_the_offers_to_process(browser, every_status):
    response = browser.get(reverse("offers"), {"status": "planets"})
    assert every_status[OfferStatus.REFUSED] not in response.context["offers"]
    assert every_status[OfferStatus.IN_PROGRESS] in response.context["offers"]


def test_the_service_refuses_an_unknown_filter():
    with pytest.raises(ValueError):
        OfferService().offers("planets")


def test_the_list_is_oldest_first(browser):
    late = offer_with_status(OfferStatus.REFUSED, reception_date=dt.date(2026, 2, 1))
    early = offer_with_status(OfferStatus.RECEIVED, reception_date=dt.date(2026, 1, 1))
    response = browser.get(reverse("offers"), {"status": "all"})
    assert list(response.context["offers"]) == [early, late]


# ===================================== CR-07 the correction ==================================


def correction(offer, **fields):
    data = {
        "submission": fields.pop("submission", ""),
        "name": offer.donor.name,
        "phone": offer.donor.phone,
        "address": offer.donor.address,
        "email": offer.donor.email,
        "reception_date": offer.reception_date.isoformat(),
        "transport_needed": "on" if offer.transport_needed else "",
        "version": offer.version,
    }
    data.update(fields)
    return data


def test_the_sheet_of_an_offer_in_progress_offers_the_correction(browser):
    offer = complete_offer()
    page = html(browser.get(reverse("offer_detail", args=[offer.reference])))
    assert reverse("offer_edit", args=[offer.reference]) in page
    assert reverse("offer_line_edit", args=[offer.reference, offer.lines.get().pk]) in page


def test_an_offer_in_progress_is_corrected(browser):
    offer = complete_offer()
    url = reverse("offer_edit", args=[offer.reference])
    assert offer.donor.name in html(browser.get(url))
    data = correction(
        offer,
        name="Amel Ben Salah",
        phone="22 999 888",
        address="Sfax",
        email="amel@example.tn",
        reception_date="2026-02-10",
        transport_needed="",
    )
    response = browser.post(url, data, follow=True)
    offer = Offer.objects.get(pk=offer.pk)
    assert (offer.donor.name, offer.donor.phone, offer.donor.address, offer.donor.email) == (
        "Amel Ben Salah",
        "22 999 888",
        "Sfax",
        "amel@example.tn",
    )
    assert offer.reception_date == dt.date(2026, 2, 10)
    assert offer.transport_needed is False
    assert any("corrected" in m for m in messages_of(response))


@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ({"name": ""}, "name"),
        ({"phone": ""}, "phone"),
        ({"email": "not-an-email"}, "email"),
        ({"reception_date": ""}, "reception_date"),
        ({"reception_date": "not a date"}, "reception_date"),
    ],
)
def test_a_wrong_correction_is_shown_and_nothing_changes(browser, fields, field):
    offer = complete_offer()
    before = (offer.donor.name, offer.donor.phone, offer.reception_date)
    response = browser.post(
        reverse("offer_edit", args=[offer.reference]), correction(offer, **fields)
    )
    assert response.status_code == 200
    assert response.context["form"].errors[field]
    offer = Offer.objects.get(pk=offer.pk)
    assert (offer.donor.name, offer.donor.phone, offer.reception_date) == before


def test_a_line_is_corrected(browser):
    offer = complete_offer()
    line = offer.lines.get()
    category = CategoryFactory(name="Tables")
    url = reverse("offer_line_edit", args=[offer.reference, line.pk])
    assert line.nature in html(browser.get(url))
    data = {
        "line-category": category.pk,
        "line-nature": "kitchen table",
        "line-quantity": "2",
        "line-description": "",
        "line-properties": "width: 1.2",
        "line-version": line.version,
    }
    browser.post(url, data)
    line.refresh_from_db()
    assert (line.category, line.nature, line.quantity, line.description) == (
        category,
        "kitchen table",
        2,
        "",
    )
    assert line.properties == {"width": 1.2}


def test_the_line_form_shows_the_current_properties(browser):
    offer = complete_offer()
    line = offer.lines.get()
    line.properties = {"width": 1.2}
    line.save()
    page = html(browser.get(reverse("offer_line_edit", args=[offer.reference, line.pk])))
    assert "width: 1.2" in page


@pytest.mark.parametrize(
    ("fields", "field"),
    [
        ({"line-nature": ""}, "nature"),
        ({"line-quantity": "0"}, "quantity"),
        ({"line-category": ""}, "category"),
    ],
)
def test_a_wrong_line_is_refused(browser, fields, field):
    offer = complete_offer()
    line = offer.lines.get()
    data = {
        "line-category": line.category_id,
        "line-nature": "chair",
        "line-quantity": "1",
        "line-version": line.version,
        **fields,
    }
    response = browser.post(reverse("offer_line_edit", args=[offer.reference, line.pk]), data)
    assert response.status_code == 200
    assert response.context["form"].errors[field]
    assert OfferLine.objects.get(pk=line.pk).nature == line.nature


def test_a_line_is_removed_but_never_the_last_one(browser):
    offer = complete_offer()
    second = OfferLineFactory(offer=offer, nature="table")
    browser.post(
        reverse("offer_line_delete", args=[offer.reference, second.pk]),
        {"line-version": second.version},
    )
    assert list(offer.lines.values_list("nature", flat=True)) == [offer.lines.get().nature]
    last = offer.lines.get()
    response = browser.post(
        reverse("offer_line_delete", args=[offer.reference, last.pk]),
        {"line-version": last.version},
        follow=True,
    )
    assert offer.lines.filter(pk=last.pk).exists()
    assert any("at least one line" in m for m in messages_of(response))


def test_a_line_of_another_offer_is_a_404(browser):
    offer, other = complete_offer(), complete_offer()
    line = other.lines.get()
    assert (
        browser.get(reverse("offer_line_edit", args=[offer.reference, line.pk])).status_code == 404
    )
    assert (
        browser.post(reverse("offer_line_delete", args=[offer.reference, line.pk])).status_code
        == 404
    )
    assert OfferLine.objects.filter(pk=line.pk).exists()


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
def test_an_offer_no_longer_in_progress_cannot_be_corrected(browser, status):
    offer = offer_with_status(status)
    line = offer.lines.get()
    donor_name = offer.donor.name
    for url in (
        reverse("offer_edit", args=[offer.reference]),
        reverse("offer_line_edit", args=[offer.reference, line.pk]),
    ):
        opened = browser.get(url, follow=True)
        assert NOT_CORRECTABLE in messages_of(opened)
    sent = browser.post(
        reverse("offer_edit", args=[offer.reference]),
        correction(offer, name="Changed"),
        follow=True,
    )
    assert NOT_CORRECTABLE in messages_of(sent)
    browser.post(reverse("offer_line_delete", args=[offer.reference, line.pk]))
    assert Donor.objects.get(pk=offer.donor_id).name == donor_name
    assert OfferLine.objects.filter(pk=line.pk).exists()
    page = html(browser.get(reverse("offer_detail", args=[offer.reference])))
    assert reverse("offer_edit", args=[offer.reference]) not in page


def test_the_service_refuses_the_correction_after_the_acceptance(member):
    offer = complete_offer()
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    line = offer.lines.get()
    with pytest.raises(InvalidOrderState, match="no longer be corrected"):
        OfferService().correct_offer(
            member,
            offer.reference,
            {"name": "X", "phone": "1"},
            reception_date=DAY,
            transport_needed=True,
        )
    with pytest.raises(InvalidOrderState):
        OfferService().correct_line(member, offer.reference, line.pk, {"nature": "x"})
    with pytest.raises(InvalidOrderState):
        OfferService().remove_line(member, offer.reference, line.pk)


def test_an_offer_refused_by_the_donor_can_be_corrected_again(member):
    offer = complete_offer()
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    from app.services import ConfirmationService

    donor_link = Offer.objects.get(pk=offer.pk).current_confirmations().get(party_type="DONOR")
    ConfirmationService().refuse(donor_link.token, "Not that day")
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.IN_PROGRESS
    OfferService().correct_offer(
        member,
        offer.reference,
        {"name": "Amel", "phone": "22 111 222"},
        reception_date=DAY,
        transport_needed=True,
    )
    assert Offer.objects.get(pk=offer.pk).donor.name == "Amel"


def test_a_correction_sent_twice_is_processed_once(browser):
    offer = complete_offer()
    data = correction(offer, name="Amel", submission="twice")
    browser.post(reverse("offer_edit", args=[offer.reference]), data)
    second = browser.post(reverse("offer_edit", args=[offer.reference]), data, follow=True)
    assert any("already sent" in m for m in messages_of(second))


# ================================ CR-08 the reception shuttle sheet ==========================


def test_the_offer_sheet_has_the_reception_shuttle_sheet_button(browser):
    offer = complete_offer()
    page = html(browser.get(reverse("offer_detail", args=[offer.reference])))
    assert "Reception shuttle sheet (PDF)" in page
    assert reverse("offer_reception_pdf", args=[offer.reference]) in page


def test_the_reception_shuttle_sheet(browser):
    offer = complete_offer(donor=DonorFactory(name="Amel", phone="22 111 222", address="Sfax"))
    offer.transport.carriers.clear()
    offer.transport.add_carrier(CarrierFactory(name="Transports Ali"))
    offer.transport.add_carrier(CarrierFactory(name="Transports Sami"))
    offer.lines.all().delete()
    OfferLineFactory(offer=offer, nature="kitchen chair", quantity=4, description="beech")
    OfferLineFactory(offer=offer, nature="table", quantity=1, description="oak")
    response = browser.get(reverse("offer_reception_pdf", args=[offer.reference]))
    assert response.status_code == 200
    assert response["Content-Disposition"] == f'inline; filename="reception-{offer.reference}.pdf"'
    assert "no-store" in response["Cache-Control"]
    assert_is_a4_pdf(response.content, f"Reception shuttle sheet - offer {offer.reference}")
    text = text_of(response.content)
    for expected in (
        offer.reference,
        "Amel",
        "22 111 222",
        "Sfax",
        "Transports Ali, Transports Sami",
        offer.transport.date.strftime("%d/%m/%Y"),
        "kitchen chair",
        "beech",
        "table",
        "oak",
        "Nature",
        "Quantity",
        "Description",
        "Signatures",
        "Donor",
        "Carrier",
        "Association member",
        "Signature:",
    ):
        assert expected in text, expected


def test_the_reception_sheet_of_an_offer_without_transport(browser):
    offer = complete_offer(transport_needed=False)
    text = text_of(browser.get(reverse("offer_reception_pdf", args=[offer.reference])).content)
    assert "No transport: the donor brings the items." in text


def test_the_reception_sheet_of_an_offer_whose_transport_is_not_planned(browser):
    offer = OfferFactory()
    OfferLineFactory(offer=offer)
    text = text_of(browser.get(reverse("offer_reception_pdf", args=[offer.reference])).content)
    assert "Not planned yet" in text


def test_the_reception_sheet_of_an_unknown_offer_is_a_404(browser):
    assert browser.get(reverse("offer_reception_pdf", args=["O-1999-999"])).status_code == 404


# ========================================== CR-11 dates ======================================


def accept(member, offer, acceptance_date):
    return OfferService().decide(
        member, offer.pk, OfferDecision.ACCEPT, {"acceptance_date": acceptance_date}
    )


@pytest.mark.parametrize("days", [0, 1, 30])
def test_an_acceptance_on_or_after_the_date_of_the_offer_is_accepted(member, days):
    offer = complete_offer(reception_date=DAY)
    accept(member, offer, DAY + dt.timedelta(days=days))
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.AWAITING_CONFIRMATION


def test_an_acceptance_before_the_date_of_the_offer_is_refused(member):
    offer = complete_offer(reception_date=DAY)
    with pytest.raises(ValidationError) as error:
        accept(member, offer, DAY - dt.timedelta(days=1))
    assert error.value.message_dict["acceptance_date"] == [
        "The acceptance date cannot be before the date of the offer (02/03/2026)."
    ]
    offer = Offer.objects.get(pk=offer.pk)
    assert offer.status == OfferStatus.IN_PROGRESS
    assert offer.acceptance_date is None
    assert not offer.current_confirmations().exists()


def test_the_default_acceptance_date_today_is_checked_too(member):
    offer = complete_offer(reception_date=dt.date(2026, 6, 1))
    with freeze_time("2026-05-01 10:00:00"), pytest.raises(ValidationError):
        accept(member, offer, None)
    with freeze_time("2026-06-01 10:00:00"):
        accept(member, offer, None)
    assert Offer.objects.get(pk=offer.pk).acceptance_date == dt.date(2026, 6, 1)


def test_the_decision_form_highlights_a_wrong_acceptance_date(browser):
    offer = complete_offer(reception_date=DAY, planned_location=StorageLocationFactory())
    data = {
        "decision": OfferDecision.ACCEPT,
        "acceptance_date": "2026-03-01",
        "planned_location": offer.planned_location.pk,
        "transport_needed": "on",
        "transport_date": "2026-03-10",
        "carriers": [CarrierFactory().pk],
    }
    response = browser.post(reverse("offer_decide", args=[offer.reference]), data)
    assert response.status_code == 200
    assert response.context["decision"].errors["acceptance_date"] == [
        "The acceptance date cannot be before the date of the offer (02/03/2026)."
    ]
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.IN_PROGRESS


def gift_data(transport_date, request_date=DAY):
    transport = TransportService().plan(transport_date, [CarrierFactory()])
    return {
        "requester": RequesterFactory(),
        "beneficiary": BeneficiaryFactory(),
        "request_date": request_date,
        "transport": transport,
    }


@pytest.mark.parametrize("days", [0, 1, 10])
def test_a_transport_on_or_after_the_request_date_is_accepted(member, days):
    item = ItemFactory()
    RedistributionService().record(
        member,
        item.reference,
        RedistributionDestination.DIRECT_GIFT,
        gift_data(DAY + dt.timedelta(days=days)),
    )
    assert Redistribution.objects.count() == 1


def test_a_transport_before_the_request_date_is_refused(member):
    item = ItemFactory()
    with pytest.raises(ValidationError) as error:
        RedistributionService().record(
            member,
            item.reference,
            RedistributionDestination.DIRECT_GIFT,
            gift_data(DAY - dt.timedelta(days=1)),
        )
    assert error.value.message_dict["transport_date"] == [
        "The transport date cannot be before the request date (02/03/2026)."
    ]
    assert not Redistribution.objects.exists()
    assert Item.objects.get(pk=item.pk).status == "IN_STOCK"


def test_a_direct_gift_without_transport_has_no_date_check(member):
    item = ItemFactory()
    data = {
        "requester": RequesterFactory(),
        "beneficiary": BeneficiaryFactory(),
        "request_date": DAY,
    }
    RedistributionService().record(
        member, item.reference, RedistributionDestination.DIRECT_GIFT, data
    )
    assert Redistribution.objects.count() == 1


def test_the_direct_gift_form_highlights_a_wrong_transport_date(browser):
    item = ItemFactory(reference="REF-0042")
    data = {
        "destination": RedistributionDestination.DIRECT_GIFT,
        "requester": RequesterFactory().pk,
        "beneficiary": BeneficiaryFactory().pk,
        "request_date": "2026-03-02",
        "transport_date": "2026-03-01",
        "carriers": [CarrierFactory().pk],
    }
    response = browser.post(reverse("redistribution_new", args=[item.reference]), data)
    assert response.status_code == 200
    assert response.context["form"].errors["transport_date"] == [
        "The transport date cannot be before the request date (02/03/2026)."
    ]
    assert not Redistribution.objects.exists()
    from app.models import Transport

    assert not Transport.objects.exists()  # the transport planned for it is undone
