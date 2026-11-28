"""Notification gateway: how emails leave the application (emails only, no SMS).

The gateway is chosen with the NOTIFICATION_GATEWAY setting (a dotted path), so tests replace it
with a fake. The default, DjangoEmailGateway, uses Django's email backend, configured with the
EMAIL_* environment variables: any SMTP provider works, and without EMAIL_HOST the emails are only
printed in the console.
"""

import logging

from django.conf import settings
from django.core.mail import send_mail
from django.utils.module_loading import import_string

logger = logging.getLogger("app.notifications")


class DjangoEmailGateway:
    """Sends the emails through Django's email backend."""

    def send_email(self, email: str, subject: str, message: str) -> None:
        send_mail(subject, message, settings.DEFAULT_FROM_EMAIL, [email], fail_silently=False)


def get_gateway():
    """Return an instance of the configured gateway."""
    return import_string(settings.NOTIFICATION_GATEWAY)()
