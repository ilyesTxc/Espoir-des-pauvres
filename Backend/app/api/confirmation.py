"""Public endpoints of a personal confirmation link: no login, the token is the key. Same rules
and same answers as the Django page (app/views/confirmation.py); no contact detail, and the token
is never sent back."""

from django.core.exceptions import ValidationError

from app.api import serializers as out
from app.api.http import CORRECT_THE_ERRORS, PUBLIC, ApiError, api, body, valid
from app.exceptions import (
    AlreadyAnswered,
    ConfirmationError,
    InvalidReason,
    OrderError,
    StockError,
)
from app.services import ConfirmationService
from app.views.confirmation import CLOSED_STATUS, PARTY_LABELS, SaleForm, order_summary


def _closed(error) -> ApiError:
    status = next((s for kind, s in CLOSED_STATUS.items() if isinstance(error, kind)), 409)
    return ApiError(status, str(error))


def _summary(confirmation, step: str) -> dict:
    order = confirmation.order.specific()
    # Only an offer has lines.
    lines = order.lines.order_by("pk") if hasattr(order, "lines") else []
    return {
        "step": step,  # "answer", "delivery" (carrier) or "sale" (dépôt-vente)
        "order": order.label,
        "party_name": confirmation.party_name,
        "party": PARTY_LABELS.get(confirmation.party_type, confirmation.party_type),
        "expires_at": out.when(confirmation.expires_at) if step == "answer" else None,
        "rows": [
            {
                "label": name,
                "value": out.when(value) if hasattr(value, "isoformat") else value,
                "type": "date" if hasattr(value, "isoformat") else "text",
            }
            for name, value in order_summary(order)
        ],
        "lines": [
            {"nature": x.nature, "quantity": x.quantity, "description": x.description}
            for x in lines
        ],
    }


@api("GET", access=PUBLIC)
def confirmation(request, token):
    service = ConfirmationService()
    try:
        found = service.load(token)
    except AlreadyAnswered as error:
        follow_up = service.follow_up(token)
        if follow_up is None:
            raise _closed(error) from None
        step, found = follow_up
        return _summary(found, step)
    except ConfirmationError as error:
        raise _closed(error) from None
    return _summary(found, "answer")


@api("POST", access=PUBLIC)
def confirm(request, token):
    try:
        order = ConfirmationService().confirm(token)
    except (ConfirmationError, OrderError) as error:
        raise _closed(error) from None
    message = f"Your confirmation of order {order.specific().label} has been recorded."
    return {"outcome": "confirm", "message": message}


@api("POST", access=PUBLIC)
def refuse(request, token):
    reason = body(request).get("reason", "")
    try:
        order = ConfirmationService().refuse(token, reason)
    except InvalidReason as error:
        raise ApiError(400, str(error), {"reason": [str(error)]}) from None
    except (ConfirmationError, OrderError) as error:
        raise _closed(error) from None
    message = (
        f"Your refusal of order {order.specific().label} has been recorded. "
        "The association has been informed."
    )
    return {"outcome": "refuse", "message": message}


@api("POST", access=PUBLIC)
def delivery(request, token):
    """The carrier confirms the delivery: the items enter the stock."""
    try:
        items = ConfirmationService().confirm_delivery(token)
    except (ConfirmationError, OrderError, StockError) as error:
        raise _closed(error) from None
    message = f"The delivery has been recorded: {len(items)} item(s) entered the stock."
    return {"outcome": "delivered", "message": message}


@api("POST", access=PUBLIC)
def sale(request, token):
    """The dépôt-vente confirms the sale and the amount paid back."""
    data = valid(SaleForm(body(request)))
    try:
        ConfirmationService().confirm_sale(token, data["sale_date"], data["paid_amount"])
    except ValidationError as error:
        fields = getattr(error, "message_dict", {})
        raise ApiError(400, CORRECT_THE_ERRORS, fields) from None
    except (ConfirmationError, OrderError, StockError) as error:
        raise _closed(error) from None
    return {"outcome": "sold", "message": "The sale and the amount paid back have been recorded."}
