from __future__ import annotations

from django.db import models, transaction


class ReferenceCounter(models.Model):
    """A named counter used to give out unique references (item references).

    Not in the class reference: infrastructure. The counter row is locked while it is
    incremented, so two requests at the same time can never get the same number, and a rolled
    back transaction does not leave a gap.
    """

    name = models.CharField(max_length=50, unique=True)
    last_value = models.PositiveIntegerField(default=0)

    def __str__(self) -> str:
        return f"{self.name}: {self.last_value}"

    @classmethod
    def next_value(cls, name: str) -> int:
        """The next number of the counter `name` (1, 2, 3...), taken inside a transaction."""
        with transaction.atomic():
            # The row is created by a migration, so the normal path is one locking read: callers
            # queue on the row lock (an INSERT on every call would deadlock under MySQL/InnoDB).
            # The insert below is only a fallback for a database where the row is missing.
            try:
                counter = cls.objects.select_for_update().get(name=name)
            except cls.DoesNotExist:
                cls.objects.bulk_create([cls(name=name)], ignore_conflicts=True)
                counter = cls.objects.select_for_update().get(name=name)
            counter.last_value += 1
            counter.save(update_fields=["last_value"])
            return counter.last_value
