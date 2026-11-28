"""Feature: Log in (US01, US02) - the scenarios of the specification sheet (Notion)."""

import pytest
from freezegun import freeze_time

from app import clock
from app.exceptions import InvalidCredentials
from app.models import Member
from app.services import AuthService
from tests.factories import DEFAULT_PASSWORD, MemberFactory
from tests.test_step02_auth import make_request

pytestmark = pytest.mark.django_db

auth = AuthService()


@pytest.fixture
def sami():
    """Given an active member account "sami"."""
    return MemberFactory(username="sami")


# Scenario: Successful login
def test_scenario_successful_login(sami):
    request = make_request()
    with freeze_time("2026-03-02 09:00:00"):
        # When the member enters "sami" and the correct password
        member = auth.login(request, "sami", DEFAULT_PASSWORD)
        now = clock.now()
    # Then the main menu is displayed (the login succeeds and a session is open)
    assert member == sami
    assert auth.current_member(request) == sami
    # And the login is recorded with its date and time
    assert Member.objects.get(pk=sami.pk).last_login == now


# Scenario: Wrong password
def test_scenario_wrong_password(sami):
    request = make_request()
    # When the member enters "sami" and a wrong password
    with pytest.raises(InvalidCredentials) as error:
        auth.login(request, "sami", "a-wrong-password")
    # Then the message "Invalid username or password" is shown
    assert str(error.value) == "Invalid username or password"
    # And no session is opened
    assert "_auth_user_id" not in request.session
    assert auth.current_member(request) is None


# Scenario: Session expired
def test_scenario_session_expired(sami):
    # Given a logged-in member inactive for longer than the session timeout
    with freeze_time("2026-03-02 09:00:00"):
        request = make_request()
        auth.login(request, "sami", DEFAULT_PASSWORD)
        request.session.save()
        key = request.session.session_key
    # When the member opens any page
    with freeze_time("2026-03-02 10:00:01"):
        # Then the login page is displayed (no member is found for the session)
        assert auth.current_member(make_request(key)) is None


def test_the_unknown_user_gets_the_same_message_as_the_wrong_password(sami):
    with pytest.raises(InvalidCredentials) as error:
        auth.login(make_request(), "nobody", "whatever")
    assert str(error.value) == "Invalid username or password"
