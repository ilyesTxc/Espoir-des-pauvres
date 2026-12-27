"""Step 9: the base of the web layer (login, logout, home menu, access rules, public confirmation
page of a personal link).

The tests run with the production settings (HTTPS redirect on), so the client speaks HTTPS.
"""

import datetime as dt
import re

import pytest
from django.test import Client
from django.urls import reverse
from freezegun import freeze_time

from app.enums import (
    ConfirmationStatus,
    ItemStatus,
    NotificationKind,
    OfferDecision,
    OfferStatus,
    RedistributionDestination,
)
from app.exceptions import InvalidOrderState, LinkCancelled
from app.models import Confirmation, Notification, Offer
from app.services import ConfirmationService, OfferService, RedistributionService
from tests.factories import (
    DEFAULT_PASSWORD,
    BeneficiaryFactory,
    CarrierFactory,
    ConfirmationFactory,
    ConsignmentShopFactory,
    ItemFactory,
    MemberFactory,
    OfferLineFactory,
    RequesterFactory,
    TransportFactory,
    complete_offer,
)

pytestmark = pytest.mark.django_db

PROTECTED = ["home", "offers", "stock", "search", "statistics", "administration"]
T0 = "2026-03-02 09:00:00"
DAY = dt.date(2026, 3, 2)


def transport_with_a_carrier():
    transport = TransportFactory()
    transport.add_carrier(CarrierFactory())
    return transport


class HttpsClient(Client):
    """A browser on the HTTPS site (production settings redirect plain HTTP)."""

    def generic(self, *args, secure=True, **kwargs):
        return super().generic(*args, secure=True, **kwargs)


@pytest.fixture
def client():
    return HttpsClient()


@pytest.fixture
def member():
    return MemberFactory(username="sami", email="sami@example.tn")


@pytest.fixture
def logged_in(client, member):
    client.post(reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD})
    return client


def html(response) -> str:
    return response.content.decode()


def link_of(offer, index=0):
    """The confirmation of the offer and its page path (as emailed: base URL + token)."""
    confirmation = list(Offer.objects.get(pk=offer.pk).current_confirmations().order_by("pk"))[
        index
    ]
    return confirmation, reverse("confirmation", args=[confirmation.token])


def offer_waiting(member):
    offer = complete_offer(created_by=member)
    offer.lines.all().delete()
    OfferLineFactory(offer=offer, nature="kitchen chair", quantity=4, description="beech")
    OfferService().decide(member, offer.pk, OfferDecision.ACCEPT)
    return Offer.objects.get(pk=offer.pk)


# ===================================== access rules ===========================================


@pytest.mark.parametrize("name", PROTECTED)
def test_every_page_needs_a_logged_in_member(client, name):
    response = client.get(reverse(name))
    assert response.status_code == 302
    assert response["Location"] == f"{reverse('login')}?next={reverse(name)}"


def test_plain_http_is_redirected_to_https(member):
    response = Client().get(reverse("login"))
    assert response.status_code == 301
    assert response["Location"].startswith("https://")


def test_a_member_cannot_open_the_administration(logged_in):
    response = logged_in.get(reverse("administration"))
    assert response.status_code == 403
    assert "Access denied" in html(response)


def test_an_administrator_opens_the_administration(client):
    MemberFactory(username="admin", is_staff=True)
    client.post(reverse("login"), {"username": "admin", "password": DEFAULT_PASSWORD})
    response = client.get(reverse("administration"))
    assert response.status_code == 200
    assert "<h1>Administration</h1>" in html(response)


@pytest.mark.parametrize("name", ["offers", "stock", "search", "statistics"])
def test_a_member_opens_each_module_page(logged_in, name):
    assert logged_in.get(reverse(name)).status_code == 200


def test_the_session_ends_after_one_hour_without_activity(client, member):
    with freeze_time(T0):
        client.post(reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD})
    with freeze_time("2026-03-02 09:59:00"):
        assert client.get(reverse("home")).status_code == 200  # activity: one more hour
    with freeze_time("2026-03-02 11:00:01"):
        response = client.get(reverse("home"))
    assert response.status_code == 302
    assert response["Location"].startswith(reverse("login"))


def test_a_deactivated_member_is_sent_back_to_the_login_page(logged_in, member):
    member.deactivate()
    assert logged_in.get(reverse("home")).status_code == 302


def test_an_unknown_page_is_a_404_page(logged_in):
    response = logged_in.get("/nowhere/")
    assert response.status_code == 404
    assert "Page not found" in html(response)


# ======================================== login ===============================================


def test_the_login_page_has_a_form_with_csrf_protection(client):
    response = client.get(reverse("login"))
    assert response.status_code == 200
    assert 'name="csrfmiddlewaretoken"' in html(response)
    assert 'type="password"' in html(response)


def test_a_successful_login_opens_the_home_page_with_the_menu(client, member):
    response = client.post(
        reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD}, follow=True
    )
    page = html(response)
    assert response.redirect_chain[-1][0] == reverse("home")
    for entry in ("Offers", "Stock", "Search", "Statistics"):
        assert entry in page
    assert "Log out" in page
    assert "Quitter" not in page
    assert "Administration" not in page  # members only see the modules they can open
    member.refresh_from_db()
    assert member.last_login is not None


def test_the_administrator_also_sees_administration_in_the_menu(client):
    MemberFactory(username="admin", is_staff=True)
    response = client.post(
        reverse("login"), {"username": "admin", "password": DEFAULT_PASSWORD}, follow=True
    )
    assert reverse("administration") in html(response)


def test_a_wrong_password_shows_the_message_and_opens_no_session(client, member):
    response = client.post(reverse("login"), {"username": "sami", "password": "wrong-one"})
    assert response.status_code == 200
    assert "Invalid username or password" in html(response)
    assert client.get(reverse("home")).status_code == 302


def test_an_unknown_user_gets_the_same_message(client):
    response = client.post(reverse("login"), {"username": "nobody", "password": "x"})
    assert "Invalid username or password" in html(response)


def test_five_failures_block_the_address(client, member):
    for _ in range(5):
        client.post(reverse("login"), {"username": "sami", "password": "wrong-one"})
    response = client.post(reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD})
    assert "Too many failed attempts" in html(response)
    assert client.get(reverse("home")).status_code == 302


def test_after_login_the_member_goes_back_to_the_asked_page(client, member):
    response = client.post(
        f"{reverse('login')}?next={reverse('stock')}",
        {"username": "sami", "password": DEFAULT_PASSWORD},
    )
    assert response["Location"] == reverse("stock")


@pytest.mark.parametrize("target", ["https://evil.example.com/", "//evil.example.com/"])
def test_a_next_page_on_another_site_is_ignored(client, member, target):
    response = client.post(
        reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD, "next": target}
    )
    assert response["Location"] == "/"


def test_a_logged_in_member_opening_the_login_page_goes_home(logged_in):
    assert logged_in.get(reverse("login"))["Location"] == reverse("home")


def test_the_login_form_refuses_a_post_without_csrf_token(member):
    browser = HttpsClient(enforce_csrf_checks=True)
    response = browser.post(reverse("login"), {"username": "sami", "password": DEFAULT_PASSWORD})
    assert response.status_code == 403


def login_with_the_form_token(referer):
    browser = HttpsClient(enforce_csrf_checks=True)
    page = html(browser.get(reverse("login")))
    token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', page).group(1)
    return browser.post(
        reverse("login"),
        {"username": "sami", "password": DEFAULT_PASSWORD, "csrfmiddlewaretoken": token},
        headers={"referer": referer},  # a browser sends it; over HTTPS Django checks it
    )


def test_the_login_works_with_the_csrf_token_of_the_form(member):
    response = login_with_the_form_token("https://testserver/connexion/")
    assert response["Location"] == "/"


def test_a_form_posted_from_another_site_is_refused_even_with_a_token(member):
    assert login_with_the_form_token("https://evil.example.com/").status_code == 403


def test_pages_send_the_security_headers(client):
    response = client.get(reverse("login"))
    assert response["X-Frame-Options"] == "DENY"
    assert "max-age=" in response["Strict-Transport-Security"]
    assert "no-cache" in response["Cache-Control"]


def test_the_stylesheet_is_linked(client):
    assert "/static/app/style.css" in html(client.get(reverse("login")))


# ======================================= logout ===============================================


def test_logout_closes_the_session(logged_in):
    response = logged_in.post(reverse("logout"), follow=True)
    assert response.redirect_chain[-1][0] == reverse("login")
    assert "You are logged out." in html(response)
    assert logged_in.get(reverse("home")).status_code == 302


def test_logout_is_not_possible_with_a_simple_link(logged_in):
    assert logged_in.get(reverse("logout")).status_code == 405
    assert logged_in.get(reverse("home")).status_code == 200


# ================================ confirmation by personal link ===============================


def test_the_link_in_the_email_opens_the_confirmation_page(client, member, gateway):
    offer_waiting(member)
    confirmation, _ = link_of(Offer.objects.get())
    path = reverse("spa_confirm", args=[confirmation.token])  # the default link (Step 19)
    assert confirmation.link.endswith(path)
    assert path in next(body for to, _, body in gateway.sent if to == confirmation.contact)


def test_the_party_sees_the_order_without_logging_in(client, member):
    offer = offer_waiting(member)
    confirmation, path = link_of(offer)
    response = client.get(path)
    page = html(response)
    assert response.status_code == 200
    assert offer.reference in page
    assert confirmation.party_name in page
    assert "as the donor" in page
    assert "kitchen chair" in page
    assert ">4<" in page
    assert offer.planned_location.name in page
    assert 'name="csrfmiddlewaretoken"' in page
    assert '<meta name="robots" content="noindex, nofollow">' in page
    assert "no-cache" in response["Cache-Control"]
    assert offer.donor.phone not in page  # no contact details on a public page
    assert "Log out" not in page


def test_the_party_confirms(client, member):
    offer = offer_waiting(member)
    confirmation, path = link_of(offer)
    response = client.post(path, {"action": "confirm"})
    assert response.status_code == 200
    assert "Your confirmation of order" in html(response)
    assert Confirmation.objects.get(pk=confirmation.pk).status == ConfirmationStatus.CONFIRMED


def test_when_every_party_confirms_the_offer_is_confirmed(client, member):
    offer = offer_waiting(member)
    for index in range(2):  # the donor and the carrier
        client.post(link_of(offer, index)[1], {"action": "confirm"})
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.CONFIRMED


def test_the_party_refuses_with_a_reason(client, member):
    offer = offer_waiting(member)
    confirmation, path = link_of(offer)
    response = client.post(path, {"action": "refuse", "reason": "We changed our mind"})
    assert "Your refusal of order" in html(response)
    assert Confirmation.objects.get(pk=confirmation.pk).status == ConfirmationStatus.REFUSED
    assert Offer.objects.get(pk=offer.pk).status == OfferStatus.IN_PROGRESS
    notice = Notification.objects.get(recipient=member, kind=NotificationKind.REFUSAL)
    assert "We changed our mind" in notice.message


@pytest.mark.parametrize("reason", ["", "   "])
def test_a_refusal_without_reason_is_shown_again_with_the_error(client, member, reason):
    offer = offer_waiting(member)
    confirmation, path = link_of(offer)
    response = client.post(path, {"action": "refuse", "reason": reason})
    assert response.status_code == 200
    assert "A refusal needs a reason." in html(response)
    assert Confirmation.objects.get(pk=confirmation.pk).status == ConfirmationStatus.PENDING


def test_an_unknown_answer_is_a_bad_request(client, member):
    _, path = link_of(offer_waiting(member))
    assert client.post(path, {"action": "maybe"}).status_code == 400


def test_an_unknown_link_is_a_404(client):
    response = client.get(reverse("confirmation", args=["not-a-real-token"]))
    assert response.status_code == 404
    assert "Invalid link." in html(response)


def test_an_expired_link_shows_the_message_and_records_nothing(client, member):
    with freeze_time(T0):
        offer = offer_waiting(member)
        confirmation, path = link_of(offer)
    with freeze_time("2026-03-10 09:00:00"):
        response = client.get(path)
        assert response.status_code == 410
        assert "This link has expired" in html(response)
        assert client.post(path, {"action": "confirm"}).status_code == 410
    assert Confirmation.objects.get(pk=confirmation.pk).answered_at is None


def test_the_first_answer_is_final(client, member):
    _, path = link_of(offer_waiting(member))
    client.post(path, {"action": "confirm"})
    response = client.post(path, {"action": "refuse", "reason": "Too late"})
    assert response.status_code == 409
    assert "already been answered" in html(response)


def test_a_link_cancelled_by_another_refusal_is_closed(client, member):
    offer = offer_waiting(member)
    client.post(link_of(offer, 0)[1], {"action": "refuse", "reason": "No"})
    response = client.get(link_of(offer, 1)[1])
    assert response.status_code == 410
    assert "cancelled" in html(response)


def test_the_confirmation_form_refuses_a_post_without_csrf_token(member):
    _, path = link_of(offer_waiting(member))
    response = HttpsClient(enforce_csrf_checks=True).post(path, {"action": "confirm"})
    assert response.status_code == 403


def test_a_redistribution_link_shows_the_item(client, member):
    item = ItemFactory(description="red sofa")
    garde = RedistributionService().record(
        member,
        item.reference,
        RedistributionDestination.GARDE_MEUBLE,
        {"deposit_date": item.entry_date, "collector": BeneficiaryFactory(name="Leila")},
    )
    confirmation = garde.current_confirmations().get()
    path = reverse("confirmation", args=[confirmation.token])
    page = html(client.get(path))
    assert item.reference in page
    assert "red sofa" in page
    assert "beneficiary" in page
    client.post(path, {"action": "confirm"})
    item.refresh_from_db()
    assert item.status == ItemStatus.LEFT


def test_the_page_calls_the_confirmation_service(client, member, monkeypatch):
    calls = []
    monkeypatch.setattr(ConfirmationService, "confirm", lambda self, token: calls.append(token))
    confirmation, path = link_of(offer_waiting(member))
    client.post(path, {"action": "confirm"})
    assert calls == [confirmation.token]


@pytest.mark.parametrize(
    ("destination", "data", "shown"),
    [
        (
            RedistributionDestination.BIANNUAL_SALE,
            lambda: {"buyer_name": "Karim", "buyer_email": "karim@example.tn"},
            ["Buyer", "Karim", "as the buyer"],
        ),
        (
            RedistributionDestination.DEPOT_VENTE,
            lambda: {"shop": ConsignmentShopFactory(name="Shop Bab Souika"), "deposit_date": DAY},
            ["Dépôt-vente", "Shop Bab Souika", "as the dépôt-vente"],
        ),
        (
            RedistributionDestination.DIRECT_GIFT,
            lambda: {
                "requester": RequesterFactory(),
                "beneficiary": BeneficiaryFactory(name="Leila"),
                "request_date": DAY,
                "transport": transport_with_a_carrier(),
            },
            ["Beneficiary", "Leila", "Transport date"],
        ),
    ],
)
def test_each_destination_shows_what_the_party_needs(client, member, destination, data, shown):
    item = ItemFactory(description="red sofa")
    redistribution = RedistributionService().record(member, item.reference, destination, data())
    confirmation = redistribution.current_confirmations().order_by("pk").first()
    page = html(client.get(reverse("confirmation", args=[confirmation.token])))
    assert "red sofa" in page
    for text in shown:
        assert text in page


def test_a_plain_order_shows_its_number_only(client):
    confirmation = ConfirmationFactory()
    page = html(client.get(reverse("confirmation", args=[confirmation.token])))
    assert f"Order #{confirmation.order_id}" in page


@pytest.mark.parametrize(
    ("error", "status"),
    [(LinkCancelled("cancelled meanwhile"), 410), (InvalidOrderState("x"), 409)],
)
def test_an_answer_that_fails_at_the_last_moment_shows_why(
    client, member, monkeypatch, error, status
):
    def fail(self, token):
        raise error

    monkeypatch.setattr(ConfirmationService, "confirm", fail)
    _, path = link_of(offer_waiting(member))
    response = client.post(path, {"action": "confirm"})
    assert response.status_code == status
    assert "Link unavailable" in html(response)
