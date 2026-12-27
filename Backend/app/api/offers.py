"""Offers (sequence diagram 1): list, record, decide, correct, receive, print."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q

from app.api import serializers as out
from app.api.http import CORRECT_THE_ERRORS, ApiError, api, body, paginate, valid
from app.enums import OfferDecision
from app.exceptions import IncompleteOffer, InvalidOrderState
from app.forms import (
    DecisionForm,
    DonorForm,
    LineEditForm,
    LineForm,
    OfferEditForm,
    OfferFilterForm,
    VersionForm,
)
from app.services import OfferService
from app.views import pdf
from app.views.lookups import offer_or_404
from app.views.offers import DECIDED, MISSING, acceptance_details
from app.views.once import once

DOCUMENTS = {  # kind -> (view, name shown, only once items exist)
    "tracking": (pdf.offer_tracking_pdf, "Print as PDF", False),
    "reception": (pdf.offer_reception_pdf, "Reception shuttle sheet (PDF)", False),
    "referencing": (pdf.offer_referencing_pdf, "Referencing sheet (PDF)", True),
    "items": (pdf.offer_items_pdf, "A4 item sheets (PDF)", True),
}


@api("GET", "POST")
def offers(request):
    return _create(request) if request.method == "POST" else _list(request)


def _list(request):
    """The offers, filtered by state (by default the ones to process); `q` looks in the reference
    and in the name of the donor."""
    form = OfferFilterForm(request.GET or None)
    found = OfferService().offers(form.filter_key()).select_related("donor")
    words = request.GET.get("q", "").strip()
    if words:
        found = found.filter(Q(reference__icontains=words) | Q(donor__name__icontains=words))
    filters = [{"value": value, "label": name} for value, name in form.fields["status"].choices]
    return {
        **paginate(request, found, out.offer_row),
        "filter": form.filter_key(),
        "filters": filters,
    }


def _create(request):
    data = body(request)
    donor, lines = data.get("donor"), data.get("lines", [])
    if not isinstance(donor, dict) or not isinstance(lines, list):
        raise ApiError(400, "An offer has a donor and a list of lines.")
    donor_form = DonorForm(donor)
    valid(donor_form, "donor.")
    line_forms = [LineForm(line if isinstance(line, dict) else {}) for line in lines]
    for number, form in enumerate(line_forms):
        valid(form, f"lines.{number}.")
    try:
        with once(request):
            offer = OfferService().create_offer(
                request.member,
                donor_form.donor_data(),
                [form.line() for form in line_forms],
                transport_needed=bool(data.get("transport_needed", True)),
            )
    except ValidationError as error:
        raise _prefixed(error) from None
    return {
        "reference": offer.reference,
        "message": f"Offer {offer.reference} saved (in progress).",
    }, 201


def _prefixed(error: ValidationError) -> ApiError:
    """The service's errors, named as the fields of the request (donor.phone, lines.category)."""
    if not hasattr(error, "error_dict"):
        return ApiError(400, " ".join(error.messages))
    fields = {}
    for name, messages in error.message_dict.items():
        group = "donor" if name in DonorForm.base_fields else "lines"
        fields[name if name == "lines" else f"{group}.{name}"] = messages
    return ApiError(400, CORRECT_THE_ERRORS, fields)


@api("GET", "PUT")
def offer(request, reference):
    found = offer_or_404(reference)
    if request.method == "PUT":
        form = OfferEditForm(body(request))
        data = valid(form)
        with once(request):
            found = OfferService().correct_offer(
                request.member,
                reference,
                form.donor_data(),
                reception_date=data["reception_date"],
                transport_needed=data["transport_needed"],
                version=data["version"],
            )
        return {**_detail(found), "message": f"Offer {reference} corrected."}
    return _detail(found)


def _detail(offer) -> dict:
    lines = list(
        offer.lines.select_related("category")
        .prefetch_related("items__current_location")
        .order_by("pk")
    )
    items = sorted(
        (item for line in lines for item in line.items.all()),
        key=lambda item: (len(item.reference), item.reference),  # in number order
    )
    history = list(offer.confirmations.order_by("request_round", "pk"))
    current = [c for c in history if c.request_round == offer.confirmation_round]
    service = OfferService()
    transport = offer.transport
    donor = offer.donor
    return {
        "reference": offer.reference,
        "version": offer.version,
        "status": out.status(offer.status, "offer"),
        "reception_date": out.when(offer.reception_date),
        "acceptance_date": out.when(offer.acceptance_date),
        "donor": {
            "name": donor.name,
            "phone": donor.phone,
            "email": donor.email,
            "address": donor.address,
        },
        "transport_needed": offer.transport_needed,
        "transport": transport
        and {
            "date": out.when(transport.date),
            "carriers": [str(c) for c in transport.carriers.all()],
            "vehicles": [str(v) for v in transport.vehicles.all()],
        },
        "planned_location": out.named(offer.planned_location),
        "lines": [_line(line) for line in lines],
        "confirmations": [out.confirmation(c) for c in current],
        "history": [out.confirmation(c) for c in history],
        "items": [
            {
                "reference": item.reference,
                "description": item.description,
                "place": item.current_location.name,
                "status": out.status(item.status, "item"),
            }
            for item in items
        ],
        "can_decide": service.can_decide(offer),
        "can_receive": service.can_confirm_receipt(offer),
        "can_correct": _correctable(service, offer),
        "documents": [
            {"label": name, "url": f"/api/offers/{offer.reference}/pdf/{kind}/"}
            for kind, (_, name, needs_items) in DOCUMENTS.items()
            if items or not needs_items
        ],
    }


def _line(line) -> dict:
    return {
        "id": line.pk,
        "version": line.version,
        "category": out.named(line.category),
        "nature": line.nature,
        "quantity": line.quantity,
        "description": line.description,
        "properties": line.properties,
        "properties_text": LineForm.initial_of(line)["properties"],
    }


def _correctable(service, offer) -> bool:
    try:
        service.check_correctable(offer)
    except InvalidOrderState:
        return False
    return True


@api("POST")
def decision(request, reference):
    found = offer_or_404(reference)
    form = DecisionForm(body(request))
    data = valid(form)
    choice = data["decision"]
    try:
        with transaction.atomic():  # a transport planned for a refused acceptance is undone
            details = acceptance_details(data) if choice == OfferDecision.ACCEPT else None
            OfferService().decide(request.member, found.pk, choice, details)
    except IncompleteOffer as error:
        fields, general = {}, []
        for name in error.missing:
            field, message = MISSING.get(name, (None, name))
            if field:
                fields[field] = [message]
            else:
                general.append(message)
        raise ApiError(400, " ".join(general) or CORRECT_THE_ERRORS, fields) from None
    except ValidationError as error:
        fields = getattr(error, "message_dict", {})
        if "date" in fields:  # the transport's date
            fields["transport_date"] = fields.pop("date")
            raise ApiError(400, CORRECT_THE_ERRORS, fields) from None
        raise
    except ValueError as error:
        raise ApiError(400, str(error)) from None
    return {**_detail(offer_or_404(reference)), "message": DECIDED[choice]}


@api("POST")
def lines(request, reference):
    offer_or_404(reference)
    form = LineForm(body(request))
    valid(form)
    with once(request):
        OfferService().add_line(request.member, reference, form.line())
    return {**_detail(offer_or_404(reference)), "message": "Line added."}, 201


@api("PUT", "DELETE")
def line(request, reference, pk):
    offer_or_404(reference)
    if request.method == "DELETE":
        version = valid(VersionForm(body(request)))["version"]
        with once(request):
            OfferService().remove_line(request.member, reference, pk, version=version)
        return {**_detail(offer_or_404(reference)), "message": "Line removed."}
    form = LineEditForm(body(request))
    data = valid(form)
    with once(request):
        OfferService().correct_line(
            request.member, reference, pk, form.full_line(), version=data["version"]
        )
    return {**_detail(offer_or_404(reference)), "message": "Line corrected."}


@api("POST")
def receipt(request, reference):
    """The member confirms that the donor brought the items (offer without transport)."""
    found = offer_or_404(reference)
    items = OfferService().confirm_receipt(request.member, found.pk)
    message = f"Receipt confirmed: {len(items)} item(s) entered the stock."
    return {**_detail(offer_or_404(reference)), "message": message}


@api("GET")
def document(request, reference, kind):
    if kind not in DOCUMENTS:
        raise ApiError(404, "Unknown document.")
    view, _, needs_items = DOCUMENTS[kind]
    found = offer_or_404(reference)
    if needs_items and not any(line.items.exists() for line in found.lines.all()):
        raise ApiError(409, "No item yet: the items are created at delivery.")
    return view(request, reference)
