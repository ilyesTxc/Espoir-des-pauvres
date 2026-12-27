from __future__ import annotations

from django.contrib.auth import BACKEND_SESSION_KEY, get_user, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from app.exceptions import InvalidCredentials, TooManyAttempts
from app.models import LoginThrottle, Member
from app.permissions import require_admin

_BACKEND = "django.contrib.auth.backends.ModelBackend"
# Shared counter for requests without an address (reserved documentation range, TEST-NET-1).
UNKNOWN_IP = "192.0.2.255"


def client_ip(request) -> str:
    """IP address of the caller. Only REMOTE_ADDR is trusted: X-Forwarded-For can be forged.

    Behind a reverse proxy, configure the proxy or the server so that REMOTE_ADDR is the
    real client address.
    """
    return request.META.get("REMOTE_ADDR") or UNKNOWN_IP


def _require_admin(actor) -> None:
    require_admin(actor, "manage accounts")


class AuthService:
    """Business service: login, logout, accounts.

    Anyone may create an account; only an administrator may deactivate or reactivate one.

    # TODO(question): the reference gives only a responsibility for this service,
    # no method names; the names below are ours.
    """

    def login(self, request, username: str, password: str) -> Member:
        """Open a session for the member.

        Raises InvalidCredentials (same message) for an unknown user, a wrong password or a
        deactivated account. After LOGIN_MAX_FAILED_ATTEMPTS failures in a row from one IP
        address, that address is blocked for LOGIN_LOCKOUT_MINUTES and every login from it
        raises TooManyAttempts, whatever the credentials.
        """
        throttle = LoginThrottle.for_ip(client_ip(request))
        if throttle.is_blocked():
            raise TooManyAttempts(
                f"Too many failed attempts. Try again in {throttle.minutes_left()} minute(s)."
            )
        member = Member.objects.filter(username=username).first()
        if member is None or not member.log_in(password):
            throttle.register_failure()
            raise InvalidCredentials("Invalid username or password")
        throttle.register_success()
        login(request, member, backend=_BACKEND)
        return member

    def logout(self, request) -> None:
        """Close the current session."""
        logout(request)

    def current_member(self, request) -> Member | None:
        """Return the member of the session, or None if there is none or it has expired."""
        if BACKEND_SESSION_KEY not in request.session:
            return None
        user = get_user(request)
        return user if isinstance(user, Member) else None

    def create_member(
        self, username: str, password: str, full_name: str, phone: str = "", email: str = ""
    ) -> Member:
        """Create an account. Only the administration page calls it (admin_required, Step 17).

        The email address is optional but, if given, must be valid; the username must be free; the
        password must pass the password rules. Raises Django's ValidationError otherwise.

        The new member is never an administrator: an administrator is created only with
        ``python manage.py createsuperuser``.
        """
        if email:
            validate_email(email)
        if Member.objects.filter(username=username).exists():
            raise ValidationError({"username": "This username is already taken."})
        candidate = Member(username=username, full_name=full_name, phone=phone, email=email)
        validate_password(password, user=candidate)
        return Member.objects.create_user(
            username=username, password=password, full_name=full_name, phone=phone, email=email
        )

    def update_member(
        self,
        actor: Member | None,
        member: Member,
        *,
        full_name: str,
        email: str = "",
        phone: str = "",
        is_admin: bool | None = None,
    ) -> Member:
        """An administrator changes an account: name (required), email (valid if given), phone,
        and the administrator role (team decision of 2026-11-29, CR-09). The last active
        administrator keeps the role. All or nothing. Raises PermissionDenied and Django's
        ValidationError. The username is never changed."""
        _require_admin(actor)
        full_name, email = _checked_account(full_name, email)
        with transaction.atomic():
            if is_admin is False:
                _keep_one_administrator(member)
            member.full_name, member.email, member.phone = full_name, email, (phone or "").strip()
            member.save(update_fields=["full_name", "email", "phone"])
            if is_admin is not None and is_admin != member.is_staff:
                member.set_admin_role(is_admin)
        return member

    def set_member_password(self, actor: Member | None, member: Member, password: str) -> None:
        """An administrator sets a new password for an account (Django's password rules); every
        session of that member ends (CR-09). Raises PermissionDenied and Django's
        ValidationError."""
        _require_admin(actor)
        validate_password(password, user=member)
        member.set_password(password)
        member.save(update_fields=["password"])
        member.log_out()

    def members(self, actor: Member | None):
        """Every account, by username. Only an administrator may list them."""
        _require_admin(actor)
        return Member.objects.order_by("username")

    def change_password(self, member: Member, old: str, new: str) -> None:
        """Change the password of a member."""
        member.change_password(old, new)

    def deactivate_member(self, actor: Member | None, member: Member) -> None:
        """Deactivate an account. Only an administrator may do it (PermissionDenied otherwise).

        Never their own account, nor the last active administrator's (ValidationError)."""
        _require_admin(actor)
        if member.pk == actor.pk:
            raise ValidationError("You cannot deactivate your own account.")
        with transaction.atomic():
            admins = _locked_administrators()
            if [admin.pk for admin in admins] == [member.pk]:
                raise ValidationError(
                    "This is the last active administrator: the account cannot be deactivated."
                )
            member.deactivate()

    def reactivate_member(self, actor: Member | None, member: Member) -> None:
        """Reactivate an account. Only an administrator may do it (PermissionDenied otherwise)."""
        _require_admin(actor)
        member.reactivate()


def _checked_account(full_name, email) -> tuple[str, str]:
    """The name (required) and the email (valid if given), stripped. Raises ValidationError."""
    full_name, email = (full_name or "").strip(), (email or "").strip()
    errors = {}
    if not full_name:
        errors["full_name"] = "The full name is required."
    if email:
        try:
            validate_email(email)
        except ValidationError:
            errors["email"] = "Enter a valid email address."
    if errors:
        raise ValidationError(errors)
    return full_name, email


def _locked_administrators() -> list[Member]:
    """The active administrators, locked until the end of the transaction, so that two removals
    at the same time cannot both pass."""
    return list(Member.objects.select_for_update().filter(is_active=True, is_staff=True))


def _keep_one_administrator(member: Member) -> None:
    """Refuse to remove the role of the last active administrator."""
    admins = _locked_administrators()
    if member.is_staff and member.is_active and len(admins) <= 1:
        raise ValidationError(
            {"is_admin": "This is the last administrator: the role cannot be removed."}
        )
