from __future__ import annotations

from django.db import models

from app import clock


class FormSubmission(models.Model):
    """The key of a web form already processed (Step 17): a second sending of the same form (double
    click, browser "resend") is recognised and not recorded twice. Technical, not in the design."""

    key = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(default=clock.now)

    def __str__(self) -> str:
        return f"Form {self.key}"
