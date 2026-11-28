from __future__ import annotations

from django.db import models


class Member(models.Model):
    """Association member."""

    username = models.CharField(max_length=150, unique=True)
    password_hash = models.CharField(max_length=255)
    full_name = models.CharField(max_length=200)
    phone = models.CharField(max_length=30, blank=True)
    is_active = models.BooleanField(default=True)
    last_login = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return self.full_name

    def log_in(self, password: str) -> bool:
        """Check the password and open a session."""
        raise NotImplementedError

    def log_out(self) -> None:
        """Close the session."""
        raise NotImplementedError

    def change_password(self, old: str, new: str) -> None:
        """Replace the password after checking the old one."""
        raise NotImplementedError

    def deactivate(self) -> None:
        """Deactivate the account."""
        raise NotImplementedError
