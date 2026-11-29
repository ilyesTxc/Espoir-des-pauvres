"""Who may change the data: the rule shared by the models and the services."""

from django.core.exceptions import PermissionDenied


def require_active_member(member) -> None:
    """Raise PermissionDenied unless `member` is an active member of the association."""
    if member is None or not getattr(member, "is_active", False):
        raise PermissionDenied("An active member is required.")
