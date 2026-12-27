"""Step 17: the corrections of the code review (docs/code-review.md), one group of tests per point.

- R1 the carrier confirms the delivery of an offer on the page of their link (US09, F1.7);
- R2 the dépôt-vente confirms the sale and the amount paid back on its link page (US17, F2.7);
- R3 the notification panel: the links of the parties without email can be passed on;
- R4 a form sent twice (double click) is processed once;
- R5 every page refuses an anonymous visitor, and the administration pages a member;
- R6 the search answers in under 2 seconds with 1000 items;
- R7 a member changes their own password.
"""

import datetime as dt
import time

import pytest
from django.urls import URLPattern, get_resolver, reverse

from app.enums import (
    ItemStatus,
    NotificationKind,
    OfferDecision,
    OfferStatus,
    PartyType,
    RedistributionDestination,
)
from app.models import FormSubmission, Item, Notification, Offer, OfferLine
from app.services import ConfirmationService, OfferService, RedistributionService
from tests.factories import (
    DEFAULT_PASSWORD,
    CategoryFactory,
    ConsignmentShopFactory,
    DonorFactory,
    ItemFactory,
    MemberFactory,
    OfferFactory,
    OfferLineFactory,
    complete_offer,
)
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

DAY = dt.date(2026, 3, 2)


def html(response) -> str:
    return response.content.decode()


def link(confirmation) -> str:
    return reverse("confirmation", args=[confirmation.token])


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


def confirmed_offer(member, quantity=3):
    """An offer with transport, confirmed by the donor and its carrier: waiting for the delivery."""
    offer = complete_offer(created_by=member)
    offer.lines.all().delete()
    OfferLineFactory(offer=offer, nature="chair", quantity=quantity)
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    offer = Offer.objects.get(pk=offer.pk)
    for confirmation in offer.current_confirmations():
        ConfirmationService().confirm(confirmation.token)
    offer = Offer.objects.get(pk=offer.pk)
    assert offer.status == OfferStatus.CONFIRMED
    return offer


def carrier_link(offer):
    return offer.current_confirmations().get(party_type=PartyType.CARRIER)


def confirmed_deposit(member):
    item = ItemFactory(description="armoire en bois")
    deposit = RedistributionService().record(
        member,
        item.reference,
        RedistributionDestination.DEPOT_VENTE,
        {"shop": ConsignmentShopFactory(name="Shop Medina"), "deposit_date": DAY},
    )
    shop_link = deposit.current_confirmations().get()
    ConfirmationService().confirm(shop_link.token)
    assert Item.objects.get(pk=item.pk).status == ItemStatus.AT_CONSIGNMENT
    return deposit, shop_link


# ============================ R1: the carrier confirms the delivery ===========================


def test_the_carrier_link_offers_to_confirm_the_delivery_once_the_offer_is_confirmed(member):
    offer = confirmed_offer(member)
    page = html(HttpsClient().get(link(carrier_link(offer))))
    assert "I confirm the delivery" in page
    assert offer.reference in page


def test_the_carrier_confirms_the_delivery_and_the_items_enter_the_stock(member):
    offer = confirmed_offer(member, quantity=3)
    response = HttpsClient().post(link(carrier_link(offer)), {"action": "delivery"})
    assert response.status_code == 200
    assert "3 items entered the stock" in html(response)
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.RECEIVED
    assert Item.objects.filter(line__offer=offer).count() == 3


def test_a_second_delivery_is_refused_and_creates_nothing(member):
    offer = confirmed_offer(member, quantity=2)
    path = link(carrier_link(offer))
    HttpsClient().post(path, {"action": "delivery"})
    again = HttpsClient().post(path, {"action": "delivery"})  # double click, or the link again
    assert again.status_code == 409
    assert Item.objects.filter(line__offer=offer).count() == 2


def test_the_donor_link_offers_no_delivery(member):
    offer = confirmed_offer(member)
    donor = offer.current_confirmations().get(party_type=PartyType.DONOR)
    response = HttpsClient().get(link(donor))
    assert response.status_code == 409
    assert "I confirm the delivery" not in html(response)


def test_the_carrier_link_before_the_offer_is_confirmed_shows_the_answers(member):
    offer = complete_offer(created_by=member)
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    offer = Offer.objects.get(pk=offer.pk)
    page = html(HttpsClient().get(link(carrier_link(offer))))
    assert "I confirm<" in page
    assert "I confirm the delivery" not in page


def test_an_unknown_action_on_the_delivery_page_is_refused(member):
    offer = confirmed_offer(member)
    response = HttpsClient().post(link(carrier_link(offer)), {"action": "sale"})
    assert response.status_code == 400
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.CONFIRMED


def test_the_delivery_page_needs_the_csrf_token(member):
    from django.test import Client

    offer = confirmed_offer(member)
    strict = Client(enforce_csrf_checks=True)
    response = strict.post(link(carrier_link(offer)), {"action": "delivery"}, secure=True)
    assert response.status_code == 403
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.CONFIRMED


# ============================== R2: the dépôt-vente confirms the sale ==========================


def test_the_shop_link_offers_to_confirm_the_sale(member):
    _, shop_link = confirmed_deposit(member)
    page = html(HttpsClient().get(link(shop_link)))
    assert "I confirm the sale" in page
    assert 'name="sale_date"' in page
    assert 'name="paid_amount"' in page


def test_the_shop_confirms_the_sale_and_the_item_leaves(member):
    deposit, shop_link = confirmed_deposit(member)
    response = HttpsClient().post(
        link(shop_link), {"action": "sale", "sale_date": "2026-04-01", "paid_amount": "80.5"}
    )
    assert "The sale of order" in html(response)
    deposit = RedistributionService().get(deposit.pk)
    assert deposit.sale_date == dt.date(2026, 4, 1)
    assert str(deposit.paid_amount) == "80.500"
    assert Item.objects.get(pk=deposit.item_id).status == ItemStatus.LEFT


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"sale_date": "", "paid_amount": "10"}, "The date of the sale is required."),
        ({"sale_date": "2026-04-01", "paid_amount": "-5"}, "at least 0"),
        ({"sale_date": "2026-04-01", "paid_amount": ""}, "The amount must be a number."),
        ({"sale_date": "2026-04-01", "paid_amount": "1.2345"}, "at most 3 decimals"),
        ({"sale_date": "not a date", "paid_amount": "10"}, "Enter a valid date."),
    ],
)
def test_a_wrong_sale_is_shown_and_nothing_is_recorded(member, data, message):
    deposit, shop_link = confirmed_deposit(member)
    response = HttpsClient().post(link(shop_link), {"action": "sale", **data})
    assert response.status_code == 200
    assert message in html(response)
    assert RedistributionService().get(deposit.pk).sale_date is None
    assert Item.objects.get(pk=deposit.item_id).status == ItemStatus.AT_CONSIGNMENT


def test_a_sold_item_cannot_be_sold_again_through_the_link(member):
    deposit, shop_link = confirmed_deposit(member)
    data = {"action": "sale", "sale_date": "2026-04-01", "paid_amount": "80"}
    HttpsClient().post(link(shop_link), data)
    again = HttpsClient().post(link(shop_link), {**data, "paid_amount": "1"})
    assert again.status_code == 409
    assert str(RedistributionService().get(deposit.pk).paid_amount) == "80.000"


def test_an_item_taken_back_cannot_be_sold_through_the_link(member):
    deposit, shop_link = confirmed_deposit(member)
    RedistributionService().take_back(member, deposit.item_id)
    response = HttpsClient().get(link(shop_link))
    assert response.status_code == 409
    assert "I confirm the sale" not in html(response)


# ================================= R3: the notification panel =================================


def offer_for_a_donor_without_email(member):
    offer = complete_offer(created_by=member, donor=DonorFactory(email=""))
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    return Offer.objects.get(pk=offer.pk)


def test_the_panel_needs_a_logged_in_member():
    response = HttpsClient().get(reverse("notifications"))
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))


def test_the_link_of_a_donor_without_email_is_shown_to_pass_on(member, browser):
    offer = offer_for_a_donor_without_email(member)
    donor = offer.current_confirmations().get(party_type=PartyType.DONOR)
    page = html(browser.get(reverse("notifications")))
    assert donor.link in page
    assert offer.donor.name in page
    assert "Donor" in page


def test_the_menu_shows_the_unread_notifications(member, browser):
    offer_for_a_donor_without_email(member)
    page = html(browser.get(reverse("home")))
    assert reverse("notifications") in page
    assert '<span class="badge">1</span>' in page


def test_a_member_does_not_see_the_links_of_another_member(member):
    offer = offer_for_a_donor_without_email(member)
    donor = offer.current_confirmations().get(party_type=PartyType.DONOR)
    other = HttpsClient()
    other.force_login(MemberFactory(username="leila"))
    assert donor.link not in html(other.get(reverse("notifications")))


def test_an_answered_link_is_no_longer_to_pass_on(member, browser):
    offer = offer_for_a_donor_without_email(member)
    donor = offer.current_confirmations().get(party_type=PartyType.DONOR)
    ConfirmationService().confirm(donor.token)
    page = html(browser.get(reverse("notifications")))
    to_pass_on = page.split("<h2>Links to pass on</h2>")[1].split("<h2>Notices</h2>")[0]
    assert donor.link not in to_pass_on
    assert "No link to pass on." in to_pass_on


def test_marking_a_notification_as_read(member, browser):
    offer_for_a_donor_without_email(member)
    notice = Notification.objects.get(recipient=member)
    response = browser.post(reverse("notification_read", args=[notice.pk]))
    assert response.status_code == 302
    notice.refresh_from_db()
    assert notice.is_read


def test_marking_all_notifications_as_read(member, browser):
    offer_for_a_donor_without_email(member)
    offer_for_a_donor_without_email(member)
    browser.post(reverse("notifications_read_all"))
    assert not Notification.objects.filter(recipient=member, read_at__isnull=True).exists()


def test_a_member_cannot_mark_the_notification_of_another_member(member):
    offer_for_a_donor_without_email(member)
    notice = Notification.objects.get(recipient=member)
    other = HttpsClient()
    other.force_login(MemberFactory(username="leila"))
    response = other.post(reverse("notification_read", args=[notice.pk]))
    assert response.status_code == 404
    notice.refresh_from_db()
    assert not notice.is_read


def test_marking_as_read_is_post_only(member, browser):
    offer_for_a_donor_without_email(member)
    notice = Notification.objects.get(recipient=member)
    assert browser.get(reverse("notification_read", args=[notice.pk])).status_code == 405


def test_a_refusal_is_shown_in_the_panel(member, browser):
    offer = complete_offer(created_by=member)
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    offer = Offer.objects.get(pk=offer.pk)
    donor = offer.current_confirmations().get(party_type=PartyType.DONOR)
    ConfirmationService().refuse(donor.token, "Not available that day")
    assert Notification.objects.filter(recipient=member, kind=NotificationKind.REFUSAL).exists()
    assert "Not available that day" in html(browser.get(reverse("notifications")))


def test_the_panel_is_never_cached(browser):
    response = browser.get(reverse("notifications"))
    assert "no-store" in response["Cache-Control"]


# =============================== R4: a form sent twice is processed once ======================


def new_offer_data(key):
    category = CategoryFactory()
    return {
        "submission": key,
        "donor-name": "Amel",
        "donor-phone": "22 111 222",
        "transport_needed": "on",
        "lines-TOTAL_FORMS": "1",
        "lines-INITIAL_FORMS": "0",
        "lines-0-category": category.pk,
        "lines-0-nature": "chair",
        "lines-0-quantity": "2",
    }


def test_the_new_offer_page_carries_a_submission_key(browser):
    assert 'name="submission"' in html(browser.get(reverse("offer_new")))


def test_a_new_offer_sent_twice_is_saved_once(browser):
    data = new_offer_data("key-1")
    first = browser.post(reverse("offer_new"), data)
    second = browser.post(reverse("offer_new"), data, follow=True)
    assert first.status_code == 302
    assert Offer.objects.count() == 1
    assert any("This offer was already saved" in m for m in messages_of(second))


def test_two_new_offers_with_their_own_keys_are_both_saved(browser):
    browser.post(reverse("offer_new"), new_offer_data("key-1"))
    browser.post(reverse("offer_new"), new_offer_data("key-2"))
    assert Offer.objects.count() == 2


def test_a_refused_form_can_be_corrected_and_sent_again_with_its_key(browser):
    data = new_offer_data("key-1")
    browser.post(reverse("offer_new"), {**data, "donor-phone": ""})  # refused: no phone
    assert Offer.objects.count() == 0
    assert not FormSubmission.objects.exists()  # the key is kept only on success
    browser.post(reverse("offer_new"), data)
    assert Offer.objects.count() == 1


def test_a_line_sent_twice_is_added_once(member, browser):
    offer = OfferFactory(created_by=member)
    data = {
        "submission": "line-key",
        "line-category": CategoryFactory().pk,
        "line-nature": "table",
        "line-quantity": "1",
    }
    browser.post(reverse("offer_add_line", args=[offer.reference]), data)
    second = browser.post(reverse("offer_add_line", args=[offer.reference]), data, follow=True)
    assert OfferLine.objects.filter(offer=offer, nature="table").count() == 1
    assert any("This line was already added" in m for m in messages_of(second))


def test_each_page_shown_gets_a_new_key(browser):
    def key(page):
        return page.split('name="submission" value="')[1].split('"')[0]

    first = key(html(browser.get(reverse("offer_new"))))
    second = key(html(browser.get(reverse("offer_new"))))
    assert first and second and first != second


# ====================== R5: access control on every address of the site =======================

# "spa" and "spa_confirm" (Step 19) serve the empty shell of the web application, without data.
PUBLIC = {"login", "confirmation", "spa", "spa_confirm"}
SAMPLE_ARGS = {"reference": "REF-0001", "pk": 1, "token": "x", "kind": "carriers"}


def every_address():
    for pattern in get_resolver().url_patterns:
        if isinstance(pattern, URLPattern) and pattern.name not in PUBLIC:
            names = list(pattern.pattern.converters)
            yield pattern.name, reverse(pattern.name, kwargs={n: SAMPLE_ARGS[n] for n in names})


@pytest.mark.parametrize(("name", "path"), list(every_address()))
def test_every_address_refuses_an_anonymous_visitor(name, path):
    client = HttpsClient()
    for method in (client.get, client.post):
        response = method(path)
        assert response.status_code in (302, 405), (name, response.status_code)
        if response.status_code == 302:
            assert response["Location"].startswith(reverse("login")), name


@pytest.mark.parametrize(
    ("name", "path"), [(n, p) for n, p in every_address() if p.startswith("/administration/")]
)
def test_every_administration_address_refuses_a_member(name, path, browser):
    for method in (browser.get, browser.post):
        assert method(path).status_code in (403, 405), name


def test_the_review_knows_every_address():
    names = {name for name, _ in every_address()}
    assert {"notifications", "notification_read", "notifications_read_all"} <= names
    assert len(names) >= 30


# ============================ R6: the search with 1000 items ================================


def _search_among_1000_items(browser):
    """The search page over 1000 items: its response and the time it took."""
    tables = CategoryFactory(name="Tables")
    line = OfferLineFactory()
    place = ItemFactory(category=tables).current_location
    Item.objects.bulk_create(
        Item(
            reference=f"PERF-{n:04d}",
            category=tables,
            description=f"table {n} en bois" if n % 2 else f"table {n} en métal",
            properties={"width": 0.5 + (n % 20) / 10},
            current_location=place,
            line=line,
            entry_date=DAY,
        )
        for n in range(999)
    )
    assert Item.objects.count() == 1000
    criteria = {
        "category": tables.pk,
        "keywords": "bois",
        "p-TOTAL_FORMS": "3",
        "p-INITIAL_FORMS": "0",
        "p-0-name": "width",
        "p-0-operator": ">",
        "p-0-value": "1",
    }
    started = time.perf_counter()
    response = browser.get(reverse("search"), criteria)
    return response, time.perf_counter() - started


def test_the_search_with_1000_items_finds_the_right_ones(browser):
    response = _search_among_1000_items(browser)[0]
    assert response.status_code == 200
    results = response.context["results"]
    assert results and all("bois" in item.description for item in results)
    assert all(item.properties["width"] > 1 for item in results)


@pytest.mark.perf
def test_the_search_answers_in_under_2_seconds_with_1000_items(browser):
    response, elapsed = _search_among_1000_items(browser)
    assert response.status_code == 200
    assert elapsed < 2, f"{elapsed:.2f} s"


# ============================== R7: a member changes their password ===========================

NEW_PASSWORD = "Une-phrase-longue-2026"


def change(browser, old=DEFAULT_PASSWORD, new=NEW_PASSWORD, again=None):
    data = {"old_password": old, "new_password": new, "new_password_again": again or new}
    return browser.post(reverse("password"), data)


def test_the_password_page_needs_a_logged_in_member():
    response = HttpsClient().get(reverse("password"))
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))


def test_the_menu_links_to_the_password_page(browser):
    assert reverse("password") in html(browser.get(reverse("home")))


def test_a_member_changes_their_password_and_stays_logged_in(member, browser):
    response = change(browser)
    assert response.status_code == 302
    member.refresh_from_db()
    assert member.check_password(NEW_PASSWORD)
    assert browser.get(reverse("home")).status_code == 200  # this session stays open


def test_the_other_sessions_end_when_the_password_changes(member, browser):
    other = HttpsClient()
    other.post(reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD})
    assert other.get(reverse("home")).status_code == 200
    change(browser)
    assert other.get(reverse("home")).status_code == 302


@pytest.mark.parametrize(
    ("kwargs", "field", "message"),
    [
        ({"old": "wrong"}, "old_password", "The current password is wrong."),
        ({"again": "something-else-2026"}, "new_password_again", "are not the same"),
        ({"new": "123"}, "new_password", "This password is too short"),
        ({"new": "password123"}, "new_password", "This password is too common"),
    ],
)
def test_a_wrong_password_change_is_refused(member, browser, kwargs, field, message):
    response = change(browser, **kwargs)
    assert response.status_code == 200
    assert any(message in e for e in response.context["form"].errors[field])
    member.refresh_from_db()
    assert member.check_password(DEFAULT_PASSWORD)


def test_the_passwords_are_never_shown_again(browser):
    page = html(change(browser, old="Xq-guess-71"))
    assert "Xq-guess-71" not in page
    assert NEW_PASSWORD not in page
