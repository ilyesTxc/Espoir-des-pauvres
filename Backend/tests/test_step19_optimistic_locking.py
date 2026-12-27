"""Optimistic locking of the records a member can correct: an offer in progress and its lines.
A save made from an older version is refused with 409, in the pages and in the API."""

import threading

import pytest
from django.db import connection, connections
from django.urls import reverse

from app.enums import OfferDecision
from app.exceptions import StaleRecord
from app.models import Donor, Offer, OfferLine
from app.services import OfferService
from tests.factories import MemberFactory, OfferFactory, OfferLineFactory, complete_offer
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

STALE = "This record was changed by someone else. Reload it."


@pytest.fixture
def member():
    return MemberFactory()


@pytest.fixture
def browser():
    client = HttpsClient()
    client.force_login(MemberFactory())
    return client


def fields(offer, **changes):
    donor = offer.donor
    return {
        "name": donor.name,
        "phone": donor.phone,
        "address": donor.address,
        "email": donor.email,
        "reception_date": offer.reception_date.isoformat(),
        "transport_needed": "on",
        "version": offer.version,
    } | changes


def correct(member, offer, version, name="First"):
    return OfferService().correct_offer(
        member,
        offer.reference,
        {"name": name, "phone": "22 111 222"},
        reception_date=offer.reception_date,
        transport_needed=True,
        version=version,
    )


def line_data(line, prefix="line-", **changes):
    data = {
        "category": line.category_id,
        "nature": line.nature,
        "quantity": line.quantity,
        "version": line.version,
    } | changes
    return {prefix + key: value for key, value in data.items()}


# ------------------------------------------ the service --------------------------------------


def test_each_correction_raises_the_version_and_an_older_one_is_refused(member):
    offer = complete_offer()
    assert offer.version == 1
    assert correct(member, offer, 1).version == 2
    with pytest.raises(StaleRecord, match=STALE):
        correct(member, offer, 1, name="Second")
    assert Offer.objects.get(pk=offer.pk).donor.name == "First"


def test_the_donor_shared_with_another_offer_outdates_that_offer_too(member):
    offer = complete_offer()
    other = OfferFactory(donor=offer.donor)
    correct(member, offer, offer.version)
    assert Offer.objects.get(pk=other.pk).version == other.version + 1
    with pytest.raises(StaleRecord):
        correct(member, other, other.version, name="Older name")


def test_lines_have_their_own_version(member):
    offer = complete_offer()
    second = OfferLineFactory(offer=offer)
    service = OfferService()
    change = {"nature": "desk", "quantity": 1, "category": second.category}
    assert service.correct_line(member, offer.reference, second.pk, change, version=1).version == 2
    with pytest.raises(StaleRecord):
        service.correct_line(member, offer.reference, second.pk, change, version=1)
    with pytest.raises(StaleRecord):
        service.remove_line(member, offer.reference, second.pk, version=1)
    assert Offer.objects.get(pk=offer.pk).version == offer.version  # the offer did not change
    service.remove_line(member, offer.reference, second.pk, version=2)
    assert not OfferLine.objects.filter(pk=second.pk).exists()


def test_a_decision_outdates_the_corrections_read_before_it(member):
    """A donor who refuses reopens the offer: a form opened before the acceptance is older."""
    offer = complete_offer()
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    assert Offer.objects.get(pk=offer.pk).version > offer.version


# ------------------------------------------ the pages ----------------------------------------


def test_the_page_refuses_an_older_offer_and_keeps_what_was_typed(browser):
    offer = complete_offer()
    url = reverse("offer_edit", args=[offer.reference])
    assert 'name="version" value="1"' in browser.get(url).content.decode()
    assert browser.post(url, fields(offer, name="First")).status_code == 302
    response = browser.post(url, fields(offer, name="Second"))
    page = response.content.decode()
    assert response.status_code == 409
    assert STALE in page and "Reload the record" in page and 'value="Second"' in page
    assert Donor.objects.get(pk=offer.donor_id).name == "First"


def test_the_page_refuses_an_older_line_and_its_removal(browser):
    offer = complete_offer()
    line = OfferLineFactory(offer=offer)
    edit = reverse("offer_line_edit", args=[offer.reference, line.pk])
    assert 'name="line-version" value="1"' in browser.get(edit).content.decode()
    assert browser.post(edit, line_data(line, nature="desk")).status_code == 302
    response = browser.post(edit, line_data(line, nature="bed"))
    assert response.status_code == 409 and STALE in response.content.decode()
    delete = reverse("offer_line_delete", args=[offer.reference, line.pk])
    response = browser.post(delete, {"line-version": 1})
    page = response.content.decode()
    assert response.status_code == 409 and STALE in page
    assert 'name="line-version" value="2"' in page  # the line as it is now
    assert OfferLine.objects.get(pk=line.pk).nature == "desk"


def test_the_page_never_saves_without_a_version(browser):
    offer = complete_offer()
    data = fields(offer, name="Changed")
    del data["version"]
    response = browser.post(reverse("offer_edit", args=[offer.reference]), data)
    assert "version is missing" in response.content.decode()
    line = OfferLineFactory(offer=offer)
    delete = reverse("offer_line_delete", args=[offer.reference, line.pk])
    assert browser.post(delete).status_code == 409
    assert OfferLine.objects.filter(pk=line.pk).exists()
    assert Donor.objects.get(pk=offer.donor_id).name == offer.donor.name


# ------------------------------------------ the API ------------------------------------------


def send(client, method, url, data):
    return getattr(client, method)(url, data, content_type="application/json")


def test_the_api_gives_the_versions_and_refuses_older_ones(browser):
    offer = complete_offer()
    line = OfferLineFactory(offer=offer)
    url = f"/api/offers/{offer.reference}/"
    read = browser.get(url).json()
    assert read["version"] == 1 and [x["version"] for x in read["lines"]] == [1, 1]
    body = fields(offer, name="First", transport_needed=True)
    assert send(browser, "put", url, body).json()["version"] == 2
    refused = send(browser, "put", url, body | {"name": "Second"})
    assert (refused.status_code, refused.json()["error"]) == (409, STALE)
    assert Donor.objects.get(pk=offer.donor_id).name == "First"

    at = f"{url}lines/{line.pk}/"
    assert send(browser, "put", at, line_data(line, prefix="", nature="desk")).status_code == 200
    for method, data in (
        ("put", line_data(line, prefix="", nature="bed")),
        ("delete", {"version": 1}),
    ):
        refused = send(browser, method, at, data)
        assert (refused.status_code, refused.json()["error"]) == (409, STALE)
    assert OfferLine.objects.get(pk=line.pk).nature == "desk"


def test_the_api_requires_the_version(browser):
    offer = complete_offer()
    line = OfferLineFactory(offer=offer)
    url = f"/api/offers/{offer.reference}/"
    body = fields(offer, transport_needed=True)
    del body["version"]
    without = line_data(line, prefix="")
    del without["version"]
    for method, address, data in (
        ("put", url, body),
        ("put", f"{url}lines/{line.pk}/", without),
        ("delete", f"{url}lines/{line.pk}/", {}),
    ):
        response = send(browser, method, address, data)
        assert response.status_code == 400 and "version" in response.json()["fields"]
    assert OfferLine.objects.filter(pk=line.pk).exists()


# ------------------------------------------ at the same time ---------------------------------


@pytest.mark.django_db(transaction=True)
def test_two_corrections_at_the_same_time_save_only_one():
    if not connection.features.has_select_for_update:
        pytest.skip("requires a database with row locks (MySQL)")
    members = [MemberFactory(), MemberFactory()]
    offer = complete_offer()
    start = threading.Barrier(2)
    results = []

    def save(member, name):
        try:
            start.wait(timeout=10)
            correct(member, offer, 1, name=name)
            results.append("saved")
        except StaleRecord:
            results.append("stale")
        finally:
            connections.close_all()

    threads = [
        threading.Thread(target=save, args=(member, name))
        for member, name in zip(members, ("First", "Second"), strict=True)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert sorted(results) == ["saved", "stale"]
    assert Offer.objects.get(pk=offer.pk).version == 2
