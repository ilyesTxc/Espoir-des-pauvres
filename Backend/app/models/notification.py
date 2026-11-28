from __future__ import annotations

from django.db import models

from app import clock
from app.enums import NotificationKind


class Notification(models.Model):
    """Entry of a member's notification panel in the web application.

    Not in the class reference: the panel shows (1) the personal link of a confirmation whose party
    has no email address, for the member to pass on, and (2) the refusals of the parties with their
    reason. Emails stay the usual channel; the panel is the fallback and the inbox.
    """

    recipient = models.ForeignKey(
        "app.Member", on_delete=models.CASCADE, related_name="notifications"
    )
    kind = models.CharField(max_length=20, choices=NotificationKind.choices)
    confirmation = models.ForeignKey(
        "app.Confirmation", null=True, blank=True, on_delete=models.CASCADE, related_name="+"
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    link = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(default=clock.now)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self) -> str:
        return f"{self.kind}: {self.title}"

    @property
    def is_read(self) -> bool:
        return self.read_at is not None

    def mark_read(self) -> None:
        """Mark as read (the first reading time is kept if it is called again)."""
        if self.read_at is None:
            self.read_at = clock.now()
            self.save(update_fields=["read_at"])
