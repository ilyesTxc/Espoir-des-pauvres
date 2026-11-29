"""Who may change the data: the rule shared by the models and the services."""

from django.core.exceptions import PermissionDenied


def require_active_member(member) -> None:
    """Raise PermissionDenied unless `member` is an active member of the association."""
    if member is None or not getattr(member, "is_active", False):
        raise PermissionDenied("An active member is required.")


def require_admin(actor, action: str) -> None:
    """Raise PermissionDenied unless `actor` is an active administrator: "Only an administrator
    can <action>."."""
    if actor is None or not getattr(actor, "is_admin", False):
        raise PermissionDenied(f"Only an administrator can {action}.")
