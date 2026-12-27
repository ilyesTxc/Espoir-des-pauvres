from __future__ import annotations

from django.db import models

from app import clock
from app.enums import HistoryEventType
from app.exceptions import HistoryIsAppendOnly


class HistoryEventQuerySet(models.QuerySet):
    """Refuses every bulk change or deletion: the history is append-only."""

    def update(self, **kwargs):
        raise HistoryIsAppendOnly("History entries cannot be changed.")

    def bulk_update(self, objs, fields, batch_size=None):
        raise HistoryIsAppendOnly("History entries cannot be changed.")

    def delete(self):
        raise HistoryIsAppendOnly("History entries cannot be deleted.")


class HistoryEvent(models.Model):
    """Append-only history entry of an item.

    Updating or deleting an entry raises HistoryIsAppendOnly. Deleting an item, a member or a
    confirmation that is referred to by an entry is refused (PROTECT).
    """

    item = models.ForeignKey("app.Item", on_delete=models.PROTECT)
    date_time = models.DateTimeField(default=clock.now)
    event_type = models.CharField(max_length=100, choices=HistoryEventType.choices)
    description = models.TextField(blank=True)
    # The member who did it. Empty when a secondary party did it through a link (see
    # `confirmation`): the reference says "done by a member" but a delivery has no member.
    member = models.ForeignKey("app.Member", null=True, blank=True, on_delete=models.PROTECT)
    confirmation = models.ForeignKey(
        "app.Confirmation", null=True, blank=True, on_delete=models.PROTECT
    )

    objects = HistoryEventQuerySet.as_manager()

    class Meta:
        ordering = ["date_time", "pk"]
        indexes = [models.Index(fields=["event_type", "date_time"], name="history_type_date_idx")]

    def __str__(self) -> str:
        return f"{self.event_type} on {self.item_id}"

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise HistoryIsAppendOnly("History entries cannot be changed.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise HistoryIsAppendOnly("History entries cannot be deleted.")
