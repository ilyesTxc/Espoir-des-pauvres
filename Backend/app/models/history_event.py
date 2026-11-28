from __future__ import annotations

from django.db import models

from app import clock


class HistoryEvent(models.Model):
    """Append-only history entry of an item."""

    item = models.ForeignKey("app.Item", on_delete=models.PROTECT)
    date_time = models.DateTimeField(default=clock.now)
    event_type = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    member = models.ForeignKey("app.Member", on_delete=models.PROTECT)
    confirmation = models.ForeignKey(
        "app.Confirmation", null=True, blank=True, on_delete=models.SET_NULL
    )

    def __str__(self) -> str:
        return f"{self.event_type} on {self.item_id}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValueError("HistoryEvent is append-only and cannot be modified.")
        super().save(*args, **kwargs)
