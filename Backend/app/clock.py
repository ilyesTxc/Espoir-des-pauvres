"""Single source of "now". All code needing the current time calls these functions.

Tests move the clock with freezegun (``freeze_time``), e.g. 7 days ahead to expire links.
"""

import datetime as dt

from django.utils import timezone

LINK_VALIDITY = dt.timedelta(days=7)


def now() -> dt.datetime:
    """Current aware datetime."""
    return timezone.now()


def today() -> dt.date:
    """Current local date."""
    return timezone.localdate()
