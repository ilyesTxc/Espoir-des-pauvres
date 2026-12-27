"""The objects of the services as JSON. Display only. Never a password, never the token of a
confirmation link."""

from __future__ import annotations

from django.utils import timezone

from app import labels


def status(value, kind: str) -> dict:
    """A stored value with its display name and the colour of its badge (app/labels.py)."""
    return {"value": value, "label": labels.label(value, kind), "tone": labels.tone(value, kind)}


def when(value) -> str | None:
    """A date or a time (local, Africa/Tunis) as ISO text."""
    if value is None:
        return None
    if hasattr(value, "hour"):
        value = timezone.localtime(value)
    return value.isoformat()


def named(element) -> dict | None:
    return None if element is None else {"id": element.pk, "name": str(element)}


def amount(value) -> str | None:
    return None if value is None else f"{value:.3f}"


def item_row(item) -> dict:
    return {
        "reference": item.reference,
        "category": item.category.name,
        "description": item.description,
        "place": item.current_location.name,
        "status": status(item.status, "item"),
    }


def event(entry) -> dict:
    """One history entry of an item: who did it is a member or a party of a link."""
    by = None
    if entry.member:
        by = str(entry.member)
    elif entry.confirmation:
        party = labels.label(entry.confirmation.party_type, "party")
        by = f"{party} {entry.confirmation.party_name}"
    return {
        "id": entry.pk,
        "date_time": when(entry.date_time),
        "kind": entry.event_type,  # chooses the icon
        "type": labels.label(entry.event_type, "event"),
        "description": entry.description,
        "by": by,
        # The answer of a party that made this entry, when one did.
        "confirmation": confirmation(entry.confirmation) if entry.confirmation else None,
    }


def confirmation(answer) -> dict:
    return {
        "id": answer.pk,
        "round": answer.request_round,
        "party": labels.label(answer.party_type, "party"),
        "name": answer.party_name,
        "status": status(answer.status, "confirmation"),
        "sent_at": when(answer.sent_at),
        "answered_at": when(answer.answered_at),
        "expires_at": when(answer.expires_at),
        "reason": answer.refusal_reason,
    }


def offer_row(offer) -> dict:
    return {
        "reference": offer.reference,
        "reception_date": when(offer.reception_date),
        "donor": offer.donor.name,
        "status": status(offer.status, "offer"),
    }


def notification(notice) -> dict:
    return {
        "id": notice.pk,
        "title": notice.title,
        "message": notice.message,
        "link": notice.link,
        "created_at": when(notice.created_at),
        "read": notice.is_read,
    }


def member(account) -> dict:
    return {
        "id": account.pk,
        "username": account.username,
        "full_name": account.full_name,
        "phone": account.phone,
        "email": account.email,
        "is_admin": account.is_staff,
        "is_active": account.is_active,
        "last_login": when(account.last_login),
    }


def backup(entry) -> dict:
    return {
        "id": entry.pk,
        "created_at": when(entry.created_at),
        "kind": entry.get_kind_display(),
    }
