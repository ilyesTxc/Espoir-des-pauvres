"""Display names of the stored values (statuses, parties, destinations...), for the pages and
the PDF documents. Display only: the stored values stay the enum values.

"Garde-meuble" and "dépôt-vente" stay as the specification writes them in English: they are the
association's names for its places (see docs/ai-notes/step-15b-english-ui.md).
"""

LABELS = {
    "offer": {
        "IN_PROGRESS": "In progress",
        "AWAITING_CONFIRMATION": "Awaiting confirmation",
        "CONFIRMED": "Confirmed (awaiting delivery)",
        "RECEIVED": "Received",
        "REFUSED": "Refused",
        "EXPIRED": "Expired",
    },
    "item": {
        "IN_STOCK": "In stock",
        "RESERVED": "Reserved",
        "AT_CONSIGNMENT": "At a dépôt-vente (can be taken back)",
        "LEFT": "Left",
    },
    "confirmation": {
        "PENDING": "Pending",
        "CONFIRMED": "Confirmed",
        "REFUSED": "Refused",
        "EXPIRED": "Expired",
        "CANCELLED": "Cancelled",
    },
    "redistribution": {
        "AWAITING_CONFIRMATION": "Awaiting confirmation",
        "DONE": "Done",
        "EXPIRED": "Expired",
        "CANCELLED": "Cancelled (refused)",
    },
    "party": {
        "DONOR": "Donor",
        "CARRIER": "Carrier",
        "BENEFICIARY": "Beneficiary",
        "CONSIGNMENT_SHOP": "Dépôt-vente",
        "BUYER": "Buyer",
    },
    "destination": {
        "GARDE_MEUBLE": "Garde-meuble (handed over to a collector)",
        "BIANNUAL_SALE": "Bi-annual sale",
        "DEPOT_VENTE": "Dépôt-vente",
        "DIRECT_GIFT": "Direct gift",
    },
    "event": {
        "CONFIRMATION": "Confirmation",
        "ENTERED_STOCK": "Entered the stock",
        "MOVED": "Change of place",
        "RESERVED": "Reserved",
        "RELEASED": "Reservation cancelled",
        "SENT_TO_CONSIGNMENT": "Left at a dépôt-vente",
        "LEFT": "Departure",
        "TAKEN_BACK": "Taken back from the dépôt-vente",
    },
    "location": {"GARDE_MEUBLE": "Garde-meuble", "DEPOT_VENTE": "Dépôt-vente"},
    "requester": {"ORGANISATION": "Organisation", "INDIVIDUAL": "Individual"},
}


# The colour of each status badge (Step 18), the same on every page: a tone of the design system
# (app/static/app/style.css, `.status-<tone>`). Display only, like LABELS; the badge always shows
# the label too, never the colour alone.
TONES = {
    "offer": {
        "IN_PROGRESS": "info",
        "AWAITING_CONFIRMATION": "warning",
        "CONFIRMED": "accent",
        "RECEIVED": "success",
        "REFUSED": "danger",
        "EXPIRED": "neutral",
    },
    "item": {
        "IN_STOCK": "success",
        "RESERVED": "warning",
        "AT_CONSIGNMENT": "accent",
        "LEFT": "neutral",
    },
    "confirmation": {
        "PENDING": "warning",
        "CONFIRMED": "success",
        "REFUSED": "danger",
        "EXPIRED": "neutral",
        "CANCELLED": "neutral",
    },
    "redistribution": {
        "AWAITING_CONFIRMATION": "warning",
        "DONE": "success",
        "EXPIRED": "neutral",
        "CANCELLED": "danger",
    },
}


def tone(value, kind: str) -> str:
    """The colour tone of the status `value` in the list `kind`; "neutral" if it has none."""
    return TONES.get(kind, {}).get(str(value), "neutral")


def label(value, kind: str) -> str:
    """The display name of `value` in the list `kind`; the value itself if it has none."""
    return LABELS.get(kind, {}).get(str(value), value)
