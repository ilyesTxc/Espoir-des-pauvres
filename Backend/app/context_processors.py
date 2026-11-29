"""Values every template may show."""

from app import clock


def link_validity(request) -> dict:
    """`link_days`: how many days a confirmation link is valid (clock.LINK_VALIDITY)."""
    return {"link_days": clock.LINK_VALIDITY.days}
