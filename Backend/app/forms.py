"""Forms of the pages. They read and type what the member enters; the services decide (required
data, rules) and their errors are shown back on the form.

TODO(question): the paper sheets are not in the repository. The fields follow the activity
diagrams and the models, in that order; adjust the layout when the sheets are shared.
"""

from __future__ import annotations

import math

from django import forms

from app.enums import LocationKind, OfferDecision
from app.models import (
    Beneficiary,
    Carrier,
    Category,
    ConsignmentShop,
    Requester,
    StorageLocation,
    Vehicle,
)
from app.services.search_service import OPERATORS

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
TEXT_AREA = forms.Textarea(attrs={"rows": 3})


def parse_value(text: str):
    """A typed value: "120" -> 120, "1.5" -> 1.5, anything else stays text.

    TODO(question) (question 5 of Step 7): a number typed in a form is stored as a number so that
    the search can compare it; a decimal comma ("1,5") stays text.
    """
    text = text.strip()
    try:
        return int(text)
    except ValueError:
        pass
    try:
        number = float(text)
    except ValueError:
        return text
    return number if math.isfinite(number) else text


def parse_properties(text: str) -> dict:
    """One property per line, written "name: value" ("largeur: 120")."""
    properties = {}
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        name, colon, value = line.partition(":")
        if not colon or not name.strip():
            raise forms.ValidationError(f"Ligne {number} : écrire « nom : valeur ».")
        properties[name.strip()] = parse_value(value)
    return properties


def garde_meubles():
    return StorageLocation.objects.filter(kind=LocationKind.GARDE_MEUBLE).order_by("name")


# ======================================= offers ===============================================


class DonorForm(forms.Form):
    """The donor part of the offer sheet."""

    name = forms.CharField(label="Nom du donateur", required=False)
    phone = forms.CharField(label="Téléphone", required=False)
    address = forms.CharField(label="Adresse", required=False, widget=TEXT_AREA)
    email = forms.CharField(label="Email", required=False)


class OfferForm(forms.Form):
    transport_needed = forms.BooleanField(
        label="Transport nécessaire (sinon le donateur apporte les objets)",
        required=False,
        initial=True,
    )


class LineForm(forms.Form):
    """One line of the offer sheet (category, nature, quantity...)."""

    category = forms.ModelChoiceField(
        label="Catégorie", queryset=Category.objects.order_by("name"), required=False
    )
    nature = forms.CharField(label="Nature", required=False)
    quantity = forms.IntegerField(label="Quantité", required=False)
    description = forms.CharField(label="Description", required=False)
    properties = forms.CharField(
        label="Propriétés (une par ligne, « nom : valeur »)", required=False, widget=TEXT_AREA
    )

    def clean_properties(self):
        return parse_properties(self.cleaned_data["properties"])

    def line(self) -> dict:
        """The line as OfferService takes it (empty fields left out: the defaults apply)."""
        return {k: v for k, v in self.cleaned_data.items() if v not in (None, "", {})}


LineFormSet = forms.formset_factory(LineForm, extra=5)


class DecisionForm(forms.Form):
    """Acceptance (Oui / Non / En cours) and the acceptance details (activity diagram 2)."""

    decision = forms.ChoiceField(
        label="Acceptation",
        choices=[
            (OfferDecision.ACCEPT, "Oui"),
            (OfferDecision.REFUSE, "Non"),
            (OfferDecision.PENDING, "En cours de traitement"),
        ],
        widget=forms.RadioSelect,
    )
    acceptance_date = forms.DateField(label="Date d'acceptation", required=False, widget=DATE)
    planned_location = forms.ModelChoiceField(
        label="Lieu de stockage prévu", queryset=garde_meubles(), required=False
    )
    transport_needed = forms.BooleanField(label="Transport nécessaire", required=False)
    transport_date = forms.DateField(label="Date du transport", required=False, widget=DATE)
    carriers = forms.ModelMultipleChoiceField(
        label="Transporteurs",
        queryset=Carrier.objects.order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    vehicles = forms.ModelMultipleChoiceField(
        label="Véhicules",
        queryset=Vehicle.objects.order_by("plate_number"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )


# ======================================== stock ===============================================


class MoveForm(forms.Form):
    location = forms.ModelChoiceField(label="Nouveau lieu", queryset=garde_meubles())


class TakeBackForm(forms.Form):
    location = forms.ModelChoiceField(
        label="Garde-meuble de retour",
        queryset=garde_meubles(),
        required=False,
        help_text="Peut rester vide s'il n'existe qu'un garde-meuble.",
    )


# ======================================== search ==============================================


class SearchForm(forms.Form):
    category = forms.ModelChoiceField(
        label="Catégorie", queryset=Category.objects.order_by("name"), required=False
    )
    keywords = forms.CharField(label="Mots-clés", required=False)


class PropertyForm(forms.Form):
    name = forms.CharField(label="Propriété", required=False)
    operator = forms.ChoiceField(
        label="Opérateur", choices=[(op, op) for op in OPERATORS], required=False
    )
    value = forms.CharField(label="Valeur", required=False)

    def condition(self):
        """(name, operator, value) for SearchService, or None for an empty row."""
        name = self.cleaned_data.get("name", "").strip()
        if not name:
            return None
        return (
            name,
            self.cleaned_data.get("operator") or "=",
            parse_value(self.cleaned_data["value"]),
        )


PropertyFormSet = forms.formset_factory(PropertyForm, extra=3)


# ==================================== redistributions =========================================


class RedistributionForm(forms.Form):
    """Common part: the date of the redistribution (today if empty)."""

    date = forms.DateField(label="Date", required=False, widget=DATE)
    transport_fields: tuple[str, ...] = ()

    def data_for_service(self) -> dict:
        return {
            k: v
            for k, v in self.cleaned_data.items()
            if v not in (None, "") and k not in self.transport_fields
        }


class GardeMeubleForm(RedistributionForm):
    deposit_date = forms.DateField(label="Date de remise", required=False, widget=DATE)
    collector = forms.ModelChoiceField(
        label="Collecteur", queryset=Beneficiary.objects.order_by("name"), required=False
    )


class BiannualSaleForm(RedistributionForm):
    estimated_amount = forms.DecimalField(label="Montant estimé (DT)", required=False)
    obtained_amount = forms.DecimalField(label="Montant obtenu (DT)", required=False)
    buyer_name = forms.CharField(label="Acheteur", required=False)
    buyer_phone = forms.CharField(label="Téléphone de l'acheteur", required=False)
    buyer_email = forms.CharField(label="Email de l'acheteur", required=False)


class ConsignmentForm(RedistributionForm):
    shop = forms.ModelChoiceField(
        label="Dépôt-vente", queryset=ConsignmentShop.objects.order_by("name"), required=False
    )
    deposit_date = forms.DateField(label="Date de dépôt", required=False, widget=DATE)
    estimated_amount = forms.DecimalField(label="Montant estimé (DT)", required=False)


class DirectGiftForm(RedistributionForm):
    requester = forms.ModelChoiceField(
        label="Demandeur", queryset=Requester.objects.order_by("name"), required=False
    )
    beneficiary = forms.ModelChoiceField(
        label="Bénéficiaire", queryset=Beneficiary.objects.order_by("name"), required=False
    )
    request_date = forms.DateField(label="Date de la demande", required=False, widget=DATE)
    transport_date = forms.DateField(
        label="Date du transport (si transport)", required=False, widget=DATE
    )
    carriers = forms.ModelMultipleChoiceField(
        label="Transporteurs",
        queryset=Carrier.objects.order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    transport_fields = ("transport_date", "carriers")


# ====================================== statistics ============================================


class StatisticsForm(forms.Form):
    """The year shown, and the parts to print ("select all or part", sequence diagram 5)."""

    year = forms.TypedChoiceField(label="Année", coerce=int)
    parts = forms.MultipleChoiceField(
        label="Parties à imprimer", required=False, widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, years=(), parts=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["year"].choices = [(y, y) for y in years]
        self.fields["parts"].choices = list(parts)


# ===================================== administration =========================================


class RestoreForm(forms.Form):
    confirm = forms.BooleanField(
        label=(
            "Je confirme : toutes les données actuelles seront remplacées par celles de cette "
            "sauvegarde."
        ),
        error_messages={"required": "Cochez la case pour confirmer la restauration."},
    )


class AccountForm(forms.Form):
    username = forms.CharField(label="Nom d'utilisateur", max_length=150)
    full_name = forms.CharField(label="Nom complet", max_length=200)
    password = forms.CharField(label="Mot de passe", strip=False, widget=forms.PasswordInput)
    phone = forms.CharField(label="Téléphone", required=False)
    email = forms.CharField(label="Email", required=False)
