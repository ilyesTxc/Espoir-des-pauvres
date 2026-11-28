"""Step 2: Member and AuthService (Gherkin: log in, wrong password, expired session)."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.sessions.backends.db import SessionStore
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import RequestFactory
from freezegun import freeze_time

from app import clock
from app.exceptions import InvalidCredentials
from app.models import Member
from app.services import AuthService
from tests.factories import DEFAULT_PASSWORD, MemberFactory

pytestmark = pytest.mark.django_db

NEW_PASSWORD = "another-pass-2"


def make_request(session_key=None, ip="10.0.0.1"):
    """A request with a session, as the session middleware would provide."""
    request = RequestFactory().post("/login", REMOTE_ADDR=ip)
    request.session = SessionStore(session_key)
    return request


def open_session(member):
    """Log the member in and save the session. Returns (request, session_key)."""
    request = make_request()
    AuthService().login(request, member.username, DEFAULT_PASSWORD)
    request.session.save()
    return request, request.session.session_key


# --- Member -------------------------------------------------------------------------------


def test_member_is_the_user_model():
    assert get_user_model() is Member


def test_member_is_saved_and_read_back():
    member = MemberFactory(full_name="Amel Ben Salah", phone="98 123 456")
    reloaded = Member.objects.get(pk=member.pk)
    assert (reloaded.full_name, reloaded.phone) == ("Amel Ben Salah", "98 123 456")
    assert reloaded.is_active
    assert reloaded.last_login is None


def test_password_is_stored_hashed():
    member = MemberFactory()
    assert member.password_hash != DEFAULT_PASSWORD
    assert DEFAULT_PASSWORD not in member.password_hash
    assert member.check_password(DEFAULT_PASSWORD)


def test_log_in_with_the_right_password_records_last_login():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        assert member.log_in(DEFAULT_PASSWORD) is True
        expected = clock.now()
    assert Member.objects.get(pk=member.pk).last_login == expected


def test_log_in_with_a_wrong_password_fails_and_changes_nothing():
    member = MemberFactory()
    assert member.log_in("wrong-password") is False
    assert Member.objects.get(pk=member.pk).last_login is None


def test_deactivated_member_cannot_log_in_even_with_the_right_password():
    member = MemberFactory()
    member.deactivate()
    assert member.log_in(DEFAULT_PASSWORD) is False


def test_change_password_replaces_the_password():
    member = MemberFactory()
    member.change_password(DEFAULT_PASSWORD, NEW_PASSWORD)
    reloaded = Member.objects.get(pk=member.pk)
    assert reloaded.check_password(NEW_PASSWORD)
    assert not reloaded.check_password(DEFAULT_PASSWORD)


def test_change_password_with_a_wrong_old_password_is_refused():
    member = MemberFactory()
    with pytest.raises(InvalidCredentials):
        member.change_password("not-the-old-one", NEW_PASSWORD)
    assert Member.objects.get(pk=member.pk).check_password(DEFAULT_PASSWORD)


def test_change_password_rejects_a_too_short_new_password():
    member = MemberFactory()
    with pytest.raises(ValidationError):
        member.change_password(DEFAULT_PASSWORD, "short")
    assert Member.objects.get(pk=member.pk).check_password(DEFAULT_PASSWORD)


def test_deactivate_is_saved():
    member = MemberFactory()
    member.deactivate()
    assert Member.objects.get(pk=member.pk).is_active is False


def test_deactivate_closes_the_open_sessions():
    member = MemberFactory()
    _, key = open_session(member)
    member.deactivate()
    assert not Session.objects.filter(session_key=key).exists()


def test_log_out_closes_only_this_members_sessions():
    mine, other = MemberFactory(), MemberFactory()
    _, my_key = open_session(mine)
    _, other_key = open_session(other)
    mine.log_out()
    assert not Session.objects.filter(session_key=my_key).exists()
    assert Session.objects.filter(session_key=other_key).exists()


# --- AuthService --------------------------------------------------------------------------


def test_login_opens_a_session_for_the_member():
    member = MemberFactory()
    request = make_request()
    returned = AuthService().login(request, member.username, DEFAULT_PASSWORD)
    assert returned == member
    assert request.session["_auth_user_id"] == str(member.pk)
    assert Member.objects.get(pk=member.pk).last_login is not None


def test_login_with_a_wrong_password_is_refused_and_opens_no_session():
    member = MemberFactory()
    request = make_request()
    with pytest.raises(InvalidCredentials):
        AuthService().login(request, member.username, "wrong-password")
    assert "_auth_user_id" not in request.session


def test_login_with_an_unknown_username_gives_the_same_error():
    member = MemberFactory()
    service = AuthService()
    with pytest.raises(InvalidCredentials) as unknown:
        service.login(make_request(), "nobody", DEFAULT_PASSWORD)
    with pytest.raises(InvalidCredentials) as wrong:
        service.login(make_request(), member.username, "wrong-password")
    assert str(unknown.value) == str(wrong.value)


def test_login_of_a_deactivated_member_is_refused():
    member = MemberFactory()
    member.deactivate()
    request = make_request()
    with pytest.raises(InvalidCredentials):
        AuthService().login(request, member.username, DEFAULT_PASSWORD)
    assert "_auth_user_id" not in request.session


def test_current_member_is_found_while_the_session_is_valid():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        _, key = open_session(member)
    with freeze_time("2026-03-01 09:59:00"):
        assert AuthService().current_member(make_request(key)) == member


def test_current_member_is_none_after_the_session_expires():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        _, key = open_session(member)
    with freeze_time("2026-03-01 10:01:00"):
        assert AuthService().current_member(make_request(key)) is None


def test_current_member_is_none_without_a_login():
    assert AuthService().current_member(make_request()) is None


def test_logout_closes_the_current_session():
    member = MemberFactory()
    request, _ = open_session(member)
    AuthService().logout(request)
    assert AuthService().current_member(request) is None


def test_session_does_not_outlive_a_deactivation():
    member = MemberFactory()
    _, key = open_session(member)
    AuthService().deactivate_member(MemberFactory(is_staff=True), member)
    assert AuthService().current_member(make_request(key)) is None


def test_create_member_hashes_the_password():
    member = AuthService().create_member("amel", "good-password-1", "Amel", "98 111 222")
    assert member.password_hash != "good-password-1"
    assert member.check_password("good-password-1")
    assert member.is_active


def test_create_member_rejects_a_weak_password():
    with pytest.raises(ValidationError):
        AuthService().create_member("amel", "short", "Amel")
    assert not Member.objects.filter(username="amel").exists()


def test_create_member_rejects_a_duplicate_username():
    AuthService().create_member("amel", "good-password-1", "Amel")
    with pytest.raises(ValidationError) as error:  # Step 10: a readable error for the form
        AuthService().create_member("amel", "good-password-2", "Other")
    assert "username" in error.value.message_dict
    assert Member.objects.filter(username="amel").count() == 1


def test_service_change_password_and_deactivate_delegate_to_the_member():
    member = MemberFactory()
    service = AuthService()
    service.change_password(member, DEFAULT_PASSWORD, NEW_PASSWORD)
    assert Member.objects.get(pk=member.pk).check_password(NEW_PASSWORD)
    service.deactivate_member(MemberFactory(is_staff=True), member)
    assert Member.objects.get(pk=member.pk).is_active is False


# --- Standard password rules --------------------------------------------------------------


@pytest.mark.parametrize(
    "password",
    [
        "short1",  # too short
        "password123",  # too common
        "1234567890",  # only digits
    ],
)
def test_create_member_applies_the_standard_password_rules(password):
    with pytest.raises(ValidationError):
        AuthService().create_member("amel", password, "Amel")
    assert not Member.objects.filter(username="amel").exists()


def test_create_member_rejects_a_password_similar_to_the_username():
    with pytest.raises(ValidationError):
        AuthService().create_member("amelbensalah", "amelbensalah1", "Amel")


# --- Account creation is open, administration is not --------------------------------------


def test_any_visitor_can_create_an_account_and_it_is_not_an_administrator():
    member = AuthService().create_member("visitor", "good-password-1", "A Visitor")
    assert member.is_active
    assert not member.is_admin
    assert not member.is_staff
    assert not member.is_superuser


def test_is_admin_needs_an_active_staff_member():
    assert MemberFactory(is_staff=True).is_admin
    assert not MemberFactory().is_admin
    assert not MemberFactory(is_staff=True, is_active=False).is_admin


def test_an_administrator_can_deactivate_an_account():
    admin, member = MemberFactory(is_staff=True), MemberFactory()
    AuthService().deactivate_member(admin, member)
    assert Member.objects.get(pk=member.pk).is_active is False


def test_a_normal_member_cannot_deactivate_an_account():
    other, member = MemberFactory(), MemberFactory()
    with pytest.raises(PermissionDenied):
        AuthService().deactivate_member(other, member)
    assert Member.objects.get(pk=member.pk).is_active is True


def test_nobody_logged_in_cannot_deactivate_an_account():
    member = MemberFactory()
    with pytest.raises(PermissionDenied):
        AuthService().deactivate_member(None, member)
    assert Member.objects.get(pk=member.pk).is_active is True


def test_a_deactivated_administrator_has_no_admin_right():
    admin, member = MemberFactory(is_staff=True), MemberFactory()
    admin.deactivate()
    with pytest.raises(PermissionDenied):
        AuthService().deactivate_member(admin, member)


# --- Reactivation -------------------------------------------------------------------------


def test_an_administrator_can_reactivate_an_account_which_can_then_log_in():
    admin, member = MemberFactory(is_staff=True), MemberFactory()
    service = AuthService()
    service.deactivate_member(admin, member)
    with pytest.raises(InvalidCredentials):
        service.login(make_request(), member.username, DEFAULT_PASSWORD)
    service.reactivate_member(admin, member)
    assert Member.objects.get(pk=member.pk).is_active is True
    assert service.login(make_request(), member.username, DEFAULT_PASSWORD) == member


def test_a_normal_member_cannot_reactivate_an_account():
    member = MemberFactory(is_active=False)
    with pytest.raises(PermissionDenied):
        AuthService().reactivate_member(MemberFactory(), member)
    assert Member.objects.get(pk=member.pk).is_active is False


def test_reactivating_an_active_account_changes_nothing():
    admin, member = MemberFactory(is_staff=True), MemberFactory()
    AuthService().reactivate_member(admin, member)
    assert Member.objects.get(pk=member.pk).is_active is True
