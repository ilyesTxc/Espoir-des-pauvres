"""Texts of the emails, in French and English (setting NOTIFICATION_LANGUAGE)."""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

_TEXTS = {
    "fr": {
        "link_subject": "Merci de confirmer votre réponse",
        "link_body": (
            "Bonjour {name}, merci de confirmer ou refuser avec votre lien personnel "
            "(valable {days} jours) : {link}"
        ),
        "refusal_subject": "Refus reçu : {name}",
        "refusal_body": "{name} ({party}) a refusé la commande n°{order}. Motif : {reason}",
    },
    "en": {
        "link_subject": "Please confirm your answer",
        "link_body": (
            "Hello {name}, please confirm or refuse using your personal link "
            "(valid {days} days): {link}"
        ),
        "refusal_subject": "Refusal received: {name}",
        "refusal_body": "{name} ({party}) refused order #{order}. Reason: {reason}",
    },
}


def _texts() -> dict:
    language = settings.NOTIFICATION_LANGUAGE
    if language not in _TEXTS:
        raise ImproperlyConfigured(
            f"NOTIFICATION_LANGUAGE must be one of {sorted(_TEXTS)}, not {language!r}."
        )
    return _TEXTS[language]


def link_message(*, name: str, link: str, days: int) -> tuple[str, str]:
    """(subject, body) sent to a party with its personal link."""
    t = _texts()
    return t["link_subject"], t["link_body"].format(name=name, link=link, days=days)


def refusal_message(*, name: str, party: str, order: int, reason: str) -> tuple[str, str]:
    """(subject, body) sent to the association member when a party refuses."""
    t = _texts()
    return (
        t["refusal_subject"].format(name=name),
        t["refusal_body"].format(name=name, party=party, order=order, reason=reason),
    )
