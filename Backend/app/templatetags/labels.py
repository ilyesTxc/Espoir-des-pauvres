"""Template filter for the display names of the stored values: {{ offer.status|label:"offer" }}."""

from django import template

from app import labels

register = template.Library()


@register.filter
def label(value, kind: str) -> str:
    """The display name of `value` in the list `kind` (see app/labels.py)."""
    return labels.label(value, kind)
