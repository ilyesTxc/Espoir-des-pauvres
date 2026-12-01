from __future__ import annotations

from django.contrib.auth.models import AbstractUser
from django.contrib.auth.password_validation import validate_password
from django.contrib.sessions.models import Session
from django.core.exceptions import PermissionDenied
from django.db import models

from app import clock
from app.exceptions import InvalidCredentials


class Member(AbstractUser):
    """Association member (the only account type; secondary actors have no account).

    An administrator (``is_staff``) manages accounts, see AuthService. The first administrator is
    created with ``python manage.py createsuperuser``. Saving a member never turns it into an
    administrator (see save); only `set_admin_role`, called by AuthService.update_member for an
    administrator, changes the role (team decision of 2026-11-29, CR-09).
    """

    # Django's AbstractUser provides: id, username, password (hashed), is_active, last_login.
    # The reference only has `full_name`, so the split first/last name fields are removed.
    first_name = None
    last_name = None

    full_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30, blank=True)

    REQUIRED_FIELDS = ["full_name"]

    def __str__(self) -> str:
        return self.full_name or self.username

    def get_full_name(self) -> str:
        return self.full_name

    def get_short_name(self) -> str:
        return self.full_name

    @property
    def password_hash(self) -> str:
        """The stored (hashed) password, named as in the class reference."""
        return self.password

    @password_hash.setter
    def password_hash(self, value: str) -> None:
        self.password = value

    @property
    def is_admin(self) -> bool:
        """An active administrator (may manage accounts)."""
        return self.is_active and self.is_staff

    def save(self, *args, **kwargs):
        """Save the member. An existing member is never turned into an administrator here (see
        set_admin_role)."""
        if (
            (self.is_staff or self.is_superuser)
            and not self._state.adding
            and not getattr(self, "_role_change", False)
        ):
            already = Member.objects.filter(pk=self.pk)
            if (self.is_staff and not already.filter(is_staff=True).exists()) or (
                self.is_superuser and not already.filter(is_superuser=True).exists()
            ):
                raise PermissionDenied("A member cannot be turned into an administrator.")
        super().save(*args, **kwargs)

    def set_admin_role(self, is_admin: bool) -> None:
        """Give or remove the administrator role (`is_staff`). Who may do it, and the rule of the
        last administrator, are AuthService.update_member's."""
        self._role_change = True
        try:
            self.is_staff = is_admin
            self.save(update_fields=["is_staff"])
        finally:
            self._role_change = False

    def log_in(self, password: str) -> bool:
        """Check the password and record the login. Opening the session is the AuthService's job.

        Returns False for a wrong password or a deactivated account. Blocking an IP address
        after repeated failures is the AuthService's job (see LoginThrottle).
        """
        if not self.is_active or not self.check_password(password):
            return False
        self.last_login = clock.now()
        self.save(update_fields=["last_login"])
        return True

    def log_out(self) -> None:
        """Close every open session of this member."""
        for session in Session.objects.filter(expire_date__gte=clock.now()):
            if session.get_decoded().get("_auth_user_id") == str(self.pk):
                session.delete()

    def change_password(self, old: str, new: str) -> None:
        """Replace the password after checking the old one.

        Raises InvalidCredentials if the old password is wrong, and Django's
        ValidationError if the new one is rejected by the password rules.
        """
        if not self.check_password(old):
            raise InvalidCredentials("Wrong password.")
        validate_password(new, user=self)
        self.set_password(new)
        self.save(update_fields=["password"])

    def deactivate(self) -> None:
        """Deactivate the account and close its sessions."""
        self.is_active = False
        self.save(update_fields=["is_active"])
        self.log_out()

    def reactivate(self) -> None:
        """Reactivate a deactivated account."""
        self.is_active = True
        self.save(update_fields=["is_active"])
