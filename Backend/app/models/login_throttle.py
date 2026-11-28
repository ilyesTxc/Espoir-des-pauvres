from __future__ import annotations

import datetime as dt

from django.conf import settings
from django.db import models, transaction

from app import clock


class LoginThrottle(models.Model):
    """Failed-login counter of one IP address.

    Not in the class reference: security infrastructure for the lockout rule
    "5 failed logins from an IP address block that address for 15 minutes".
    The counter covers every username, including unknown ones.
    """

    ip_address = models.GenericIPAddressField(unique=True)
    failed_count = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    def __str__(self) -> str:
        return f"{self.ip_address} ({self.failed_count} failures)"

    @classmethod
    def for_ip(cls, ip_address: str) -> LoginThrottle:
        """Return the counter of an address, creating it if needed."""
        throttle, _ = cls.objects.get_or_create(ip_address=ip_address)
        return throttle

    def is_blocked(self) -> bool:
        """Tell whether logins from this address are refused."""
        return self.locked_until is not None and clock.now() < self.locked_until

    def minutes_left(self) -> int:
        """Whole minutes before the block ends (rounded up), 0 if not blocked."""
        if not self.is_blocked():
            return 0
        seconds = (self.locked_until - clock.now()).total_seconds()
        return int(-(-seconds // 60))

    def register_failure(self) -> None:
        """Count a failed login; block the address at LOGIN_MAX_FAILED_ATTEMPTS in a row.

        While the address is blocked nothing changes (the block is not extended).
        """
        with transaction.atomic():
            fresh = type(self).objects.select_for_update().get(pk=self.pk)
            self.failed_count, self.locked_until = fresh.failed_count, fresh.locked_until
            if self.is_blocked():
                return
            if self.locked_until is not None:  # a past block: start again from zero
                self.locked_until = None
                self.failed_count = 0
            self.failed_count += 1
            if self.failed_count >= settings.LOGIN_MAX_FAILED_ATTEMPTS:
                self.locked_until = clock.now() + dt.timedelta(
                    minutes=settings.LOGIN_LOCKOUT_MINUTES
                )
                self.failed_count = 0
            self.save(update_fields=["failed_count", "locked_until"])

    def register_success(self) -> None:
        """Forget the failures after a successful login."""
        if self.failed_count or self.locked_until is not None:
            self.failed_count = 0
            self.locked_until = None
            self.save(update_fields=["failed_count", "locked_until"])
