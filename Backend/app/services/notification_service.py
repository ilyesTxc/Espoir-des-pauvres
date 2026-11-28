from __future__ import annotations

import logging

from app import clock
from app.enums import ConfirmationStatus, NotificationKind
from app.gateways import get_gateway
from app.models import Member, Notification

logger = logging.getLogger(__name__)


class NotificationService:
    """Business service: the notification panel of a member.

    A member only ever sees and changes their own notifications.
    """

    def for_member(self, member: Member, *, unread_only: bool = False):
        """The member's notifications, newest first."""
        notifications = Notification.objects.filter(recipient=member)
        if unread_only:
            notifications = notifications.filter(read_at__isnull=True)
        return notifications

    def unread_count(self, member: Member) -> int:
        """Number of unread notifications (the badge of the panel)."""
        return self.for_member(member, unread_only=True).count()

    def pending_links(self, member: Member):
        """Links the member still has to pass on: not answered and not expired yet."""
        return Notification.objects.filter(
            recipient=member,
            kind=NotificationKind.LINK_TO_DELIVER,
            confirmation__status=ConfirmationStatus.PENDING,
            confirmation__expires_at__gt=clock.now(),
        )

    def mark_read(self, member: Member, notification_id: int) -> Notification:
        """Mark one of the member's notifications as read.

        Raises Notification.DoesNotExist if it does not exist or belongs to someone else.
        """
        notification = Notification.objects.get(pk=notification_id, recipient=member)
        notification.mark_read()
        return notification

    def mark_all_read(self, member: Member) -> int:
        """Mark all the member's unread notifications as read. Returns how many changed."""
        return self.for_member(member, unread_only=True).update(read_at=clock.now())

    def notify(
        self, member: Member, kind: str, title: str, message: str, *, confirmation=None
    ) -> Notification:
        """Put a notice in the member's panel and email it when the member has an address.

        The notice is saved first; a failing email is logged and never raised.
        """
        notice = Notification.objects.create(
            recipient=member, kind=kind, confirmation=confirmation, title=title, message=message
        )
        if member.email:
            try:
                get_gateway().send_email(member.email, title, message)
            except Exception:
                logger.exception("The notice %s could not be emailed.", notice.pk)
        return notice
