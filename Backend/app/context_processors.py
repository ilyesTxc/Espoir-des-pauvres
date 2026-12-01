"""Values every template may show."""

import secrets

from django.utils.functional import SimpleLazyObject

from app import clock
from app.services import NotificationService


def link_validity(request) -> dict:
    """`link_days`: how many days a confirmation link is valid (clock.LINK_VALIDITY)."""
    return {"link_days": clock.LINK_VALIDITY.days}


def unread_notifications(request) -> dict:
    """`unread_notifications`: the badge of the Notifications menu entry (logged-in member)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {}
    return {"unread_notifications": NotificationService().unread_count(user)}


def submission_key(request) -> dict:
    """`submission_key`: a new random key for each page shown, put in the forms that must be
    processed only once (app/views/once.py). Made only if the page uses it."""
    return {"submission_key": SimpleLazyObject(lambda: secrets.token_urlsafe(24))}
