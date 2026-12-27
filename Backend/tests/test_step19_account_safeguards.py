"""An administrator cannot deactivate their own account or the last active administrator, in the
pages and in the API."""

import threading

import pytest
from django.core.exceptions import ValidationError
from django.db import connection, connections
from django.urls import reverse

from app.models import Member
from app.services import AuthService, auth_service
from tests.factories import MemberFactory
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

OWN = "You cannot deactivate your own account."
LAST = "This is the last active administrator: the account cannot be deactivated."


@pytest.fixture
def admin():
    return MemberFactory(is_staff=True)


@pytest.fixture
def browser(admin):
    client = HttpsClient()
    client.force_login(admin)
    return client


def active(member) -> bool:
    return Member.objects.get(pk=member.pk).is_active


def page_after(browser, member) -> str:
    url = reverse("account_deactivate", args=[member.pk])
    return browser.post(url, follow=True).content.decode()


def api_after(browser, member):
    response = browser.post(f"/api/administration/accounts/{member.pk}/deactivate/")
    return response.status_code, response.json()


def test_the_service_refuses_the_own_account_even_with_other_administrators(admin):
    MemberFactory(is_staff=True)
    with pytest.raises(ValidationError, match=OWN):
        AuthService().deactivate_member(admin, admin)
    assert active(admin)


def test_the_service_refuses_the_last_active_administrator(admin):
    """Reached when the actor was deactivated after their account was read."""
    other = MemberFactory(is_staff=True)
    Member.objects.filter(pk=admin.pk).update(is_active=False)
    with pytest.raises(ValidationError, match=LAST):
        AuthService().deactivate_member(admin, other)
    assert active(other)


def test_another_administrator_can_be_deactivated(admin):
    other = MemberFactory(is_staff=True)
    AuthService().deactivate_member(admin, other)
    assert not active(other) and active(admin)


def test_the_page_refuses_the_own_account(browser, admin):
    assert OWN in page_after(browser, admin)
    assert active(admin)


def test_the_api_refuses_the_own_account(browser, admin):
    status, data = api_after(browser, admin)
    assert (status, data["error"]) == (400, OWN)
    assert active(admin)


@pytest.fixture
def target_is_the_last(monkeypatch):
    """The other administrators were deactivated meanwhile: only the target is left."""
    target = MemberFactory(is_staff=True)
    monkeypatch.setattr(auth_service, "_locked_administrators", lambda: [target])
    return target


def test_the_page_refuses_the_last_administrator(browser, target_is_the_last):
    assert "last active administrator" in page_after(browser, target_is_the_last)
    assert active(target_is_the_last)


def test_the_api_refuses_the_last_administrator(browser, target_is_the_last):
    status, data = api_after(browser, target_is_the_last)
    assert (status, data["error"]) == (400, LAST)
    assert active(target_is_the_last)


@pytest.mark.django_db(transaction=True)
def test_two_administrators_cannot_deactivate_each_other_at_the_same_time():
    if not connection.features.has_select_for_update:
        pytest.skip("requires a database with row locks (MySQL)")
    first, second = MemberFactory(is_staff=True), MemberFactory(is_staff=True)
    start = threading.Barrier(2)
    results = []

    def deactivate(actor, target):
        try:
            start.wait(timeout=10)
            AuthService().deactivate_member(actor, target)
            results.append("done")
        except ValidationError:
            results.append("refused")
        finally:
            connections.close_all()

    pairs = [(first, second), (second, first)]
    threads = [
        threading.Thread(target=deactivate, args=(Member.objects.get(pk=a.pk), t)) for a, t in pairs
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert sorted(results) == ["done", "refused"]
    assert Member.objects.filter(is_active=True, is_staff=True).count() == 1
