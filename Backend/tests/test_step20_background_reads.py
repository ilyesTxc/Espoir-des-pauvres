"""The reads a page makes by itself (every 30 s) never keep a session alive (US02)."""

import datetime as dt

import pytest
from django.contrib.sessions.models import Session
from django.utils import timezone

from tests.factories import MemberFactory
from tests.test_step09_web_base import HttpsClient

pytestmark = pytest.mark.django_db

BACKGROUND = {"HTTP_X_BACKGROUND": "1"}


@pytest.fixture
def browser():
    client = HttpsClient()
    client.force_login(MemberFactory())
    client.get("/api/me/")
    return client


def expire_in(minutes: int):
    Session.objects.update(expire_date=timezone.now() + dt.timedelta(minutes=minutes))


def minutes_left() -> float:
    return (Session.objects.get().expire_date - timezone.now()).total_seconds() / 60


@pytest.mark.parametrize("path", ["/api/me/", "/api/dashboard/"])
def test_a_background_read_leaves_the_expiry_alone(browser, path):
    expire_in(10)
    response = browser.get(path, **BACKGROUND)
    assert response.status_code == 200 and "sessionid" not in response.cookies
    assert minutes_left() < 11


def test_a_read_the_member_makes_renews_the_session(browser):
    expire_in(10)
    browser.get("/api/me/")
    assert minutes_left() > 50


def test_a_background_read_after_the_hour_is_refused(browser):
    expire_in(-1)
    assert browser.get("/api/me/", **BACKGROUND).status_code == 401


def test_the_header_changes_nothing_for_a_change(browser):
    expire_in(10)
    browser.post("/api/notifications/read/", **BACKGROUND)
    assert minutes_left() > 50
