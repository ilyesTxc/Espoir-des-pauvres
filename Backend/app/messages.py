"""Texts of the emails, in English (default, as the interface) or French (setting
NOTIFICATION_LANGUAGE)."""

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
        "refusal_body": "{name} ({party}) a refusé la commande {order}. Motif : {reason}",
        "confirmed_subject": "Commande {order} confirmée",
        "confirmed_body": "Toutes les parties ont confirmé la commande {order}.",
        "backup_failed_subject": "Échec de la sauvegarde automatique",
        "backup_failed_body": (
            "La sauvegarde automatique de la nuit a échoué deux fois. Erreur : {error}. "
            "Faites une sauvegarde depuis la page Administration."
        ),
    },
    "en": {
        "link_subject": "Please confirm your answer",
        "link_body": (
            "Hello {name}, please confirm or refuse using your personal link "
            "(valid {days} days): {link}"
        ),
        "refusal_subject": "Refusal received: {name}",
        "refusal_body": "{name} ({party}) refused order {order}. Reason: {reason}",
        "confirmed_subject": "Order {order} confirmed",
        "confirmed_body": "All the parties confirmed order {order}.",
        "backup_failed_subject": "Automatic backup failed",
        "backup_failed_body": (
            "The nightly automatic backup failed twice. Error: {error}. "
            "Make a backup from the Administration page."
        ),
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
    texts = _texts()
    return texts["link_subject"], texts["link_body"].format(name=name, link=link, days=days)


def refusal_message(*, name: str, party: str, order: str, reason: str) -> tuple[str, str]:
    """(subject, body) sent to the association member when a party refuses."""
    texts = _texts()
    return (
        texts["refusal_subject"].format(name=name),
        texts["refusal_body"].format(name=name, party=party, order=order, reason=reason),
    )


def order_confirmed_message(*, order: str) -> tuple[str, str]:
    """(subject, body) sent to the association member when every party confirmed an order."""
    texts = _texts()
    return texts["confirmed_subject"].format(order=order), texts["confirmed_body"].format(
        order=order
    )


def backup_failed_message(*, error: str) -> tuple[str, str]:
    """(subject, body) sent to the members when the nightly backup failed (sequence diagram 6)."""
    texts = _texts()
    return texts["backup_failed_subject"], texts["backup_failed_body"].format(error=error)
