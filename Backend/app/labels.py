"""French names of the stored values (statuses, parties, destinations...), for the pages and
the PDF documents. Display only: the stored values stay the enum values."""

LABELS = {
    "offer": {
        "IN_PROGRESS": "En cours de traitement",
        "AWAITING_CONFIRMATION": "En attente de confirmation",
        "CONFIRMED": "Confirmée (en attente de livraison)",
        "RECEIVED": "Reçue",
        "REFUSED": "Refusée",
        "EXPIRED": "Expirée",
    },
    "item": {
        "IN_STOCK": "En stock",
        "RESERVED": "Réservé",
        "AT_CONSIGNMENT": "En dépôt-vente (peut être repris)",
        "LEFT": "Sorti",
    },
    "confirmation": {
        "PENDING": "En attente",
        "CONFIRMED": "Confirmé",
        "REFUSED": "Refusé",
        "EXPIRED": "Expiré",
        "CANCELLED": "Annulé",
    },
    "redistribution": {
        "AWAITING_CONFIRMATION": "En attente de confirmation",
        "DONE": "Effectuée",
        "EXPIRED": "Expirée",
        "CANCELLED": "Annulée (refusée)",
    },
    "party": {
        "DONOR": "Donateur",
        "CARRIER": "Transporteur",
        "BENEFICIARY": "Bénéficiaire",
        "CONSIGNMENT_SHOP": "Dépôt-vente",
        "BUYER": "Acheteur",
    },
    "destination": {
        "GARDE_MEUBLE": "Garde-meuble (remise à un collecteur)",
        "BIANNUAL_SALE": "Vente biannuelle",
        "DEPOT_VENTE": "Dépôt-vente",
        "DIRECT_GIFT": "Don direct",
    },
    "event": {
        "CONFIRMATION": "Confirmation",
        "ENTERED_STOCK": "Entrée en stock",
        "MOVED": "Changement de lieu",
        "RESERVED": "Réservé",
        "RELEASED": "Réservation annulée",
        "SENT_TO_CONSIGNMENT": "Déposé en dépôt-vente",
        "LEFT": "Sortie",
        "TAKEN_BACK": "Repris du dépôt-vente",
    },
    "location": {"GARDE_MEUBLE": "Garde-meuble", "DEPOT_VENTE": "Dépôt-vente"},
}


def label(value, kind: str) -> str:
    """The French name of `value` in the list `kind`; the value itself if it has none."""
    return LABELS.get(kind, {}).get(str(value), value)
