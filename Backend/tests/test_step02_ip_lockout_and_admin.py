"""Step 2 (security): per-IP login lockout and administrator creation rules."""

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.test import RequestFactory
from freezegun import freeze_time

from app.exceptions import InvalidCredentials, TooManyAttempts
from app.models import LoginThrottle, Member
from app.services import AuthService
from app.services.auth_service import UNKNOWN_IP
from tests.factories import DEFAULT_PASSWORD, MemberFactory
from tests.test_step02_auth import make_request

pytestmark = pytest.mark.django_db

IP = "203.0.113.7"
OTHER_IP = "203.0.113.8"


def fail(times, ip=IP, username="nobody"):
    """Make `times` failed logins from an IP address."""
    for _ in range(times):
        with pytest.raises(InvalidCredentials):
            AuthService().login(make_request(ip=ip), username, "wrong-password")


def login(member, ip=IP, password=DEFAULT_PASSWORD):
    return AuthService().login(make_request(ip=ip), member.username, password)


# --- Blocking an IP address -----------------------------------------------------------------


def test_four_failures_do_not_block_the_address():
    member = MemberFactory()
    fail(4, username=member.username)
    assert login(member) == member


def test_five_failures_block_the_address_even_for_the_right_password():
    member = MemberFactory()
    fail(5, username=member.username)
    with pytest.raises(TooManyAttempts):
        login(member)


def test_the_blocked_attempt_opens_no_session_and_keeps_last_login_empty():
    member = MemberFactory()
    fail(5, username=member.username)
    request = make_request(ip=IP)
    with pytest.raises(TooManyAttempts):
        AuthService().login(request, member.username, DEFAULT_PASSWORD)
    assert "_auth_user_id" not in request.session
    assert Member.objects.get(pk=member.pk).last_login is None


def test_the_block_covers_every_account_from_that_address():
    one, two = MemberFactory(), MemberFactory()
    fail(5, username=one.username)
    with pytest.raises(TooManyAttempts):
        login(two)


def test_the_account_itself_is_not_locked_another_address_can_log_in():
    member = MemberFactory()
    fail(5, username=member.username)
    assert login(member, ip=OTHER_IP) == member


def test_another_address_is_not_affected():
    member = MemberFactory()
    fail(5)
    assert login(member, ip=OTHER_IP) == member


def test_failures_with_unknown_usernames_count_too():
    member = MemberFactory()
    fail(5, username="does-not-exist")
    with pytest.raises(TooManyAttempts):
        login(member)


def test_failures_on_a_deactivated_account_count_too():
    member = MemberFactory(is_active=False)
    fail(5, username=member.username)
    with pytest.raises(TooManyAttempts):
        login(MemberFactory())


def test_failures_are_counted_across_different_usernames():
    a, b = MemberFactory(), MemberFactory()
    fail(2, username=a.username)
    fail(3, username=b.username)
    with pytest.raises(TooManyAttempts):
        login(a)


def test_a_successful_login_resets_the_count():
    member = MemberFactory()
    fail(4, username=member.username)
    login(member)
    fail(4, username=member.username)  # four more, still below five
    assert login(member) == member


# --- The block lasts 15 minutes ---------------------------------------------------------------


def test_the_block_lasts_fifteen_minutes():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        fail(5, username=member.username)
    with freeze_time("2026-03-01 09:14:59"), pytest.raises(TooManyAttempts):
        login(member)
    with freeze_time("2026-03-01 09:15:00"):
        assert login(member) == member


def test_attempts_during_the_block_do_not_extend_it():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        fail(5, username=member.username)
    with freeze_time("2026-03-01 09:10:00"):
        for _ in range(3):
            with pytest.raises(TooManyAttempts):
                login(member, password="wrong-password")
    with freeze_time("2026-03-01 09:15:01"):
        assert login(member) == member


def test_after_the_block_ends_the_count_starts_again_from_zero():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        fail(5, username=member.username)
    with freeze_time("2026-03-01 10:00:00"):
        fail(4, username=member.username)
        assert login(member) == member


def test_the_message_says_how_long_to_wait_and_names_no_account():
    member = MemberFactory()
    with freeze_time("2026-03-01 09:00:00"):
        fail(5, username=member.username)
    with freeze_time("2026-03-01 09:05:00"), pytest.raises(TooManyAttempts) as blocked:
        login(member)
    assert "10 minute" in str(blocked.value)
    assert member.username not in str(blocked.value)


def test_the_block_is_stored_in_the_database():
    fail(5)
    throttle = LoginThrottle.objects.get(ip_address=IP)
    assert throttle.is_blocked()
    assert LoginThrottle.objects.get(ip_address=IP).locked_until is not None


# --- Which address is used --------------------------------------------------------------------


def test_a_forged_x_forwarded_for_header_does_not_dodge_the_block():
    member = MemberFactory()
    fail(5, username=member.username)
    request = RequestFactory().post("/login", REMOTE_ADDR=IP, HTTP_X_FORWARDED_FOR="198.51.100.1")
    request.session = make_request().session
    with pytest.raises(TooManyAttempts):
        AuthService().login(request, member.username, DEFAULT_PASSWORD)


def test_a_request_without_an_address_is_still_counted():
    request = RequestFactory().post("/login")
    del request.META["REMOTE_ADDR"]
    request.session = make_request().session
    with pytest.raises(InvalidCredentials):
        AuthService().login(request, "nobody", "wrong-password")
    assert LoginThrottle.objects.filter(ip_address=UNKNOWN_IP).exists()


# --- Administrators --------------------------------------------------------------------------


def test_createsuperuser_creates_an_administrator(monkeypatch):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", "admin-secret-9x")
    call_command(
        "createsuperuser",
        interactive=False,
        username="boss",
        full_name="The Boss",
        verbosity=0,
    )
    boss = Member.objects.get(username="boss")
    assert boss.is_admin
    assert boss.is_superuser
    assert boss.check_password("admin-secret-9x")


def test_create_member_has_no_way_to_ask_for_admin_rights():
    with pytest.raises(TypeError):
        AuthService().create_member("sneaky", "good-password-1", "S", is_staff=True)


@pytest.mark.parametrize("flag", ["is_staff", "is_superuser"])
def test_an_existing_member_cannot_be_turned_into_an_administrator(flag):
    member = MemberFactory()
    setattr(member, flag, True)
    with pytest.raises(PermissionDenied):
        member.save()
    reloaded = Member.objects.get(pk=member.pk)
    assert reloaded.is_staff is False
    assert reloaded.is_superuser is False
    assert not reloaded.is_admin


def test_a_failed_promotion_with_update_fields_is_refused_too():
    member = MemberFactory()
    member.is_staff = True
    with pytest.raises(PermissionDenied):
        member.save(update_fields=["is_staff"])
    assert Member.objects.get(pk=member.pk).is_staff is False


def test_an_administrator_can_still_be_saved_and_edited():
    admin = MemberFactory(is_staff=True, is_superuser=True)
    admin.phone = "71 111 222"
    admin.save()
    assert Member.objects.get(pk=admin.pk).phone == "71 111 222"


def test_admin_actions_do_not_make_anyone_an_administrator():
    admin, member = MemberFactory(is_staff=True), MemberFactory()
    service = AuthService()
    service.deactivate_member(admin, member)
    service.reactivate_member(admin, member)
    member.change_password(DEFAULT_PASSWORD, "another-pass-2")
    assert not Member.objects.get(pk=member.pk).is_admin
