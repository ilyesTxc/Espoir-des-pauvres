from __future__ import annotations

import logging
import secrets

from django.conf import settings
from django.db import models

from app import clock
from app.enums import ConfirmationStatus, NotificationKind, PartyType
from app.exceptions import (
    AlreadyAnswered,
    DeliveryFailed,
    InvalidReason,
    InvalidToken,
    LinkCancelled,
    LinkExpired,
)
from app.gateways import get_gateway
from app.messages import link_message, refusal_message
from app.models.notification import Notification

MAX_REASON_LENGTH = 1000
logger = logging.getLogger(__name__)


def _new_token() -> str:
    return secrets.token_urlsafe(32)


def _default_expiry():
    return clock.now() + clock.LINK_VALIDITY


class Confirmation(models.Model):
    """Confirmation of an order by one party.

    The party has no account: it answers through a personal link that carries `token`.
    The link is valid for 7 days and the first answer (confirm or refuse) is final.
    """

    order = models.ForeignKey("app.Order", on_delete=models.CASCADE, related_name="confirmations")
    party_type = models.CharField(max_length=20, choices=PartyType.choices)
    party_name = models.CharField(max_length=200)
    # Email address that receives the personal link (the reference's `contact`).
    contact = models.EmailField(max_length=254)
    token = models.CharField(max_length=64, unique=True, default=_new_token)
    status = models.CharField(
        max_length=20,
        choices=ConfirmationStatus.choices,
        default=ConfirmationStatus.PENDING,
    )
    sent_at = models.DateTimeField(null=True, blank=True)
    answered_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(default=_default_expiry)
    # Added (not in the reference): the reason given when the party refuses.
    refusal_reason = models.TextField(blank=True)
    # Added (not in the reference): which request of the order this confirmation belongs to.
    # An order asked again after a refusal starts a new round; old answers do not count.
    request_round = models.PositiveSmallIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.party_type} {self.party_name} ({self.status})"

    @property
    def link(self) -> str:
        """The personal link of the party."""
        return f"{settings.CONFIRMATION_LINK_BASE_URL}{self.token}"

    def _open_for_answer(self, token: str) -> None:
        """Check that this token may answer now. Raises a ConfirmationError otherwise.

        The token is checked first, so a wrong token learns nothing about the state.
        """
        if not isinstance(token, str) or not secrets.compare_digest(
            token.encode(), self.token.encode()
        ):
            raise InvalidToken("Invalid link.")
        self.require_open()

    def require_open(self) -> None:
        """Check that the link can still be used.

        Raises AlreadyAnswered, LinkCancelled or LinkExpired (an overdue link then becomes
        EXPIRED). The status is re-read from the database first.
        """
        # Re-read the status: the order may have cancelled or expired this link meanwhile.
        if self.pk is not None:
            self.refresh_from_db(fields=["status"])
        if self.status in (ConfirmationStatus.CONFIRMED, ConfirmationStatus.REFUSED):
            raise AlreadyAnswered("This confirmation has already been answered.")
        if self.status == ConfirmationStatus.CANCELLED:
            raise LinkCancelled("This link was cancelled: the order was refused by another party.")
        if self.status == ConfirmationStatus.EXPIRED or self.is_expired():
            if self.status != ConfirmationStatus.EXPIRED:
                self.status = ConfirmationStatus.EXPIRED
                self.save(update_fields=["status"])
            raise LinkExpired("This link has expired")

    def send(self) -> None:
        """Email the personal link to `contact`.

        Without an email address the link is put in the notification panel of the association
        member who created the order, to pass it on (see Notification); nothing is raised and
        `sent_at` stays empty. With an address, `sent_at` is set once the email has been handed to
        the provider; DeliveryFailed is raised if it could not be sent. Raises AlreadyAnswered /
        LinkExpired if the link is no longer usable.
        """
        self.require_open()
        subject, body = link_message(
            name=self.party_name, link=self.link, days=clock.LINK_VALIDITY.days
        )
        if not self.contact:
            self._put_link_in_the_panel(subject, body)
            return
        try:
            get_gateway().send_email(self.contact, subject, body)
        except Exception as exc:
            logger.warning("Email for confirmation %s failed: %s", self.pk, exc)
            raise DeliveryFailed(f"The email could not be sent: {exc}") from exc
        self.sent_at = clock.now()
        self.save(update_fields=["sent_at"])

    def send_to_panel(self) -> None:
        """Put the link in the member's notification panel (used when the email cannot be sent)."""
        subject, body = link_message(
            name=self.party_name, link=self.link, days=clock.LINK_VALIDITY.days
        )
        self._put_link_in_the_panel(subject, body)

    def _put_link_in_the_panel(self, subject: str, body: str) -> None:
        # One entry per confirmation: sending again does not pile up duplicates.
        Notification.objects.get_or_create(
            confirmation=self,
            kind=NotificationKind.LINK_TO_DELIVER,
            defaults={
                "recipient": self.order.created_by,
                "title": subject,
                "message": body,
                "link": self.link,
            },
        )

    def confirm(self, token: str) -> None:
        """Confirm with the token.

        Raises InvalidToken (wrong token), AlreadyAnswered (first answer is final) or
        LinkExpired (older than 7 days; the status then becomes EXPIRED) or
        LinkCancelled (the order was refused by another party).
        """
        self._open_for_answer(token)
        self.status = ConfirmationStatus.CONFIRMED
        self.answered_at = clock.now()
        self.save(update_fields=["status", "answered_at"])

    def refuse(self, token: str, reason: str) -> None:
        """Refuse with the token and a reason typed by the party.

        The reason (text, 1 to 1000 characters) is stored and emailed to the association member
        who created the order. Errors as for confirm, plus InvalidReason. A failure to notify the
        member never undoes the refusal.
        """
        self._open_for_answer(token)
        if not isinstance(reason, str) or not reason.strip():
            raise InvalidReason("A refusal needs a reason.")
        reason = reason.strip()
        if len(reason) > MAX_REASON_LENGTH:
            raise InvalidReason(f"The reason is too long (maximum {MAX_REASON_LENGTH} characters).")
        self.status = ConfirmationStatus.REFUSED
        self.answered_at = clock.now()
        self.refusal_reason = reason
        self.save(update_fields=["status", "answered_at", "refusal_reason"])
        self._notify_member_of_refusal()

    def _notify_member_of_refusal(self) -> None:
        """Put the refusal in the member's panel, and email it if the member has an address."""
        member = self.order.created_by
        subject, body = refusal_message(
            name=self.party_name,
            party=self.get_party_type_display(),
            order=self.order.specific().label,
            reason=self.refusal_reason,
        )
        Notification.objects.create(
            recipient=member,
            kind=NotificationKind.REFUSAL,
            confirmation=self,
            title=subject,
            message=body,
        )
        if not member.email:
            logger.warning("Member %s has no email address: refusal only in the panel.", member.pk)
            return
        try:
            get_gateway().send_email(member.email, subject, body)
        except Exception:
            logger.exception("The refusal of confirmation %s could not be emailed.", self.pk)

    def is_expired(self) -> bool:
        """Tell whether the link has expired (7 days after its creation)."""
        return clock.now() >= self.expires_at
