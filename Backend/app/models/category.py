from __future__ import annotations

from django.db import models


class Category(models.Model):
    """Item category."""

    name = models.CharField(max_length=200)
    parent = models.ForeignKey(
        "self", null=True, blank=True, on_delete=models.PROTECT, related_name="children"
    )

    class Meta:
        verbose_name_plural = "categories"

    def __str__(self) -> str:
        return self.name

    def subcategories(self):
        """Return the direct subcategories."""
        return self.children.all()
