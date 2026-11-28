"""Offer pages (sequence diagram 1, activity diagram 2): the list to process, a new offer with its
lines, the offer sheet with its decision and the state of its confirmations."""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from app.enums import OfferDecision, OfferStatus
from app.exceptions import IncompleteOffer, InvalidOrderState
from app.forms import DecisionForm, DonorForm, LineForm, LineFormSet, OfferForm
from app.models import Item, Offer
from app.services import OfferService, TransportService
from app.views.access import member_required
from app.views.errors import show_errors

# What IncompleteOffer names -> the field to highlight ("highlight missing fields", sequence 1).
MISSING = {
    "lines": (None, "Ajoutez au moins une ligne à l'offre."),
    "planned_location": ("planned_location", "À compléter pour accepter l'offre."),
    "transport": ("transport_date", "À compléter : un transport est nécessaire."),
    "carriers": ("carriers", "À compléter : au moins un transporteur."),
}
DECIDED = {
    OfferDecision.ACCEPT: "Offre acceptée : les liens de confirmation sont envoyés (7 jours).",
    OfferDecision.REFUSE: "Offre refusée (gardée pour les statistiques).",
    OfferDecision.PENDING: "Décision reportée : l'offre reste en cours de traitement.",
}


@member_required
def offer_list(request):
    offers = OfferService().offers_to_process().select_related("donor")
    return render(request, "offers/list.html", {"offers": offers})


@member_required
def offer_new(request):
    form = OfferForm(request.POST or None, initial={"transport_needed": True})
    donor = DonorForm(request.POST or None, prefix="donor")
    lines = LineFormSet(request.POST or None, prefix="lines")
    if request.method == "POST" and all([form.is_valid(), donor.is_valid(), lines.is_valid()]):
        try:
            offer = OfferService().create_offer(
                request.member,
                {k: v for k, v in donor.cleaned_data.items() if v},
                [line.line() for line in lines if line.has_changed()],
                transport_needed=form.cleaned_data["transport_needed"],
            )
        except ValidationError as error:
            show_errors(donor, error)
        else:
            messages.success(
                request, f"Offre {offer.reference} enregistrée (en cours de traitement)."
            )
            return redirect("offer_detail", offer.reference)
    return render(request, "offers/new.html", {"form": form, "donor": donor, "lines": lines})


@member_required
def offer_detail(request, reference):
    offer = _offer(reference)
    return _sheet(request, offer, _decision_form(offer), LineForm(prefix="line"))


@require_POST
@member_required
def offer_decide(request, reference):
    offer = _offer(reference)
    form = DecisionForm(request.POST)
    if form.is_valid():
        decision = form.cleaned_data["decision"]
        try:
            with transaction.atomic():  # a transport planned for a refused acceptance is undone
                details = _details(form.cleaned_data) if decision == OfferDecision.ACCEPT else None
                OfferService().decide(request.member, offer.pk, decision, details)
        except IncompleteOffer as error:
            for name in error.missing:
                field, message = MISSING.get(name, (None, name))
                form.add_error(field, message)
        except ValidationError as error:
            show_errors(form, error, fields={"date": "transport_date"})
        except (InvalidOrderState, ValueError) as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, DECIDED[decision])
            return redirect("offer_detail", reference)
    return _sheet(request, _offer(reference), form, LineForm(prefix="line"))


@require_POST
@member_required
def offer_add_line(request, reference):
    offer = _offer(reference)
    line = LineForm(request.POST, prefix="line")
    if line.is_valid():
        try:
            OfferService().add_line(request.member, reference, line.line())
        except (ValidationError, InvalidOrderState) as error:
            show_errors(line, error)
        else:
            messages.success(request, "Ligne ajoutée.")
            return redirect("offer_detail", reference)
    return _sheet(request, offer, _decision_form(offer), line)


@require_POST
@member_required
def offer_receive(request, reference):
    """The member confirms that the donor brought the items (offer without transport)."""
    offer = _offer(reference)
    try:
        items = OfferService().confirm_receipt(request.member, offer.pk)
    except InvalidOrderState as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Réception confirmée : {len(items)} objet(s) entré(s) en stock.")
    return redirect("offer_detail", reference)


# --- helpers -------------------------------------------------------------------------------


def _offer(reference) -> Offer:
    try:
        return OfferService().get_offer(reference)
    except Offer.DoesNotExist:
        raise Http404("Unknown offer.") from None


def _decision_form(offer) -> DecisionForm:
    initial = {"transport_needed": offer.transport_needed}
    if offer.planned_location_id:
        initial["planned_location"] = offer.planned_location
    return DecisionForm(initial=initial)


def _details(data) -> dict:
    """The acceptance details as Offer.accept takes them; a transport is planned when the member
    entered one (its date or carriers)."""
    details = {"transport_needed": data["transport_needed"]}
    if data["acceptance_date"]:
        details["acceptance_date"] = data["acceptance_date"]
    if data["planned_location"]:
        details["planned_location"] = data["planned_location"]
    if data["transport_needed"] and (data["transport_date"] or data["carriers"]):
        details["transport"] = TransportService().plan(
            data["transport_date"], data["carriers"], data["vehicles"]
        )
    return details


def _sheet(request, offer, decision, line, status=200):
    return render(
        request,
        "offers/detail.html",
        {
            "offer": offer,
            "lines": offer.lines.select_related("category").order_by("pk"),
            "confirmations": offer.current_confirmations().order_by("pk"),
            "items": Item.objects.filter(line__offer=offer).order_by("reference"),
            "decision": decision,
            "line": line,
            "in_progress": offer.status == OfferStatus.IN_PROGRESS,
            "can_receive": offer.status == OfferStatus.CONFIRMED and not offer.transport_needed,
        },
        status=status,
    )
