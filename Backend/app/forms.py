"""Forms of the pages. They read and type what the member enters; the services decide (required
data, rules) and their errors are shown back on the form.

TODO(question): the paper sheets are not in the repository. The fields follow the activity
diagrams and the models, in that order; adjust the layout when the sheets are shared.
"""

from __future__ import annotations

import math

from django import forms

from app.enums import LocationKind, OfferDecision
from app.labels import label
from app.models import (
    Beneficiary,
    Carrier,
    Category,
    ConsignmentShop,
    Requester,
    StorageLocation,
    Vehicle,
)
from app.services.offer_service import ALL_FILTER, OFFER_FILTERS, TO_PROCESS_FILTER
from app.services.search_service import OPERATORS

DATE = forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
TEXT_AREA = forms.Textarea(attrs={"rows": 3})
# Empty rows of the offer sheet and of the search form (more lines are added later on the sheet).
NEW_OFFER_LINE_ROWS = 5
PROPERTY_ROWS = 3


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
    """One property per line, written "name: value" ("width: 1.2")."""
    properties = {}
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        name, colon, value = line.partition(":")
        if not colon or not name.strip():
            raise forms.ValidationError(f'Line {number}: write "name: value".')
        properties[name.strip()] = parse_value(value)
    return properties


def storage_places():
    """Every place an item can be at (garde-meubles and dépôt-ventes)."""
    return StorageLocation.objects.order_by("name", "pk")


def garde_meubles():
    return StorageLocation.objects.filter(kind=LocationKind.GARDE_MEUBLE).order_by("name")


# ======================================= offers ===============================================


class DonorForm(forms.Form):
    """The donor part of the offer sheet."""

    name = forms.CharField(label="Donor's name", required=False)
    phone = forms.CharField(label="Phone", required=False)
    address = forms.CharField(label="Address", required=False, widget=TEXT_AREA)
    email = forms.CharField(label="Email", required=False)

    def donor_data(self) -> dict:
        """The fields entered (empty ones left out), as OfferService.create_offer takes them."""
        return {k: v for k, v in self.cleaned_data.items() if v}


class OfferFilterForm(forms.Form):
    """The filter of the offers list (CR-07): offers to process (default), all, or one status."""

    status = forms.ChoiceField(label="Show", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        names = {TO_PROCESS_FILTER: "Offers to process", ALL_FILTER: "All offers"}
        self.fields["status"].choices = [
            (key, names.get(key) or label(key, "offer")) for key in OFFER_FILTERS
        ]

    def filter_key(self) -> str:
        """The chosen filter; the default one when nothing (or something unknown) is sent."""
        if self.is_bound and self.is_valid() and self.cleaned_data["status"]:
            return self.cleaned_data["status"]
        return TO_PROCESS_FILTER


class VersionForm(forms.Form):
    """The version of a record when the member read it (optimistic locking)."""

    version = forms.IntegerField(
        widget=forms.HiddenInput,
        error_messages={"required": "Reload the record: its version is missing."},
    )


class OfferEditForm(VersionForm):
    """The correction of an offer in progress (CR-07): its donor, its date, the transport."""

    name = forms.CharField(label="Donor's name", required=False)
    phone = forms.CharField(label="Phone", required=False)
    address = forms.CharField(label="Address", required=False, widget=TEXT_AREA)
    email = forms.CharField(label="Email", required=False)
    reception_date = forms.DateField(label="Date of the offer", required=False, widget=DATE)
    transport_needed = forms.BooleanField(
        label="Transport needed (otherwise the donor brings the items)", required=False
    )

    @staticmethod
    def initial_of(offer) -> dict:
        donor = offer.donor
        return {
            "name": donor.name,
            "phone": donor.phone,
            "address": donor.address,
            "email": donor.email,
            "reception_date": offer.reception_date,
            "transport_needed": offer.transport_needed,
            "version": offer.version,
        }

    def donor_data(self) -> dict:
        return {key: self.cleaned_data[key] for key in ("name", "phone", "address", "email")}


class OfferForm(forms.Form):
    transport_needed = forms.BooleanField(
        label="Transport needed (otherwise the donor brings the items)",
        required=False,
        initial=True,
    )


class LineForm(forms.Form):
    """One line of the offer sheet (category, nature, quantity...)."""

    category = forms.ModelChoiceField(
        label="Category", queryset=Category.objects.order_by("name"), required=False
    )
    nature = forms.CharField(label="Nature", required=False)
    quantity = forms.IntegerField(label="Quantity", required=False)
    description = forms.CharField(label="Description", required=False)
    properties = forms.CharField(
        label='Properties (one per line, "name: value")', required=False, widget=TEXT_AREA
    )

    def clean_properties(self):
        return parse_properties(self.cleaned_data["properties"])

    def line(self) -> dict:
        """The line as OfferService takes it (empty fields left out: the defaults apply)."""
        return {k: v for k, v in self.cleaned_data.items() if v not in (None, "", {})}

    def full_line(self) -> dict:
        """Every field of the line, empty ones too: a correction replaces each field (CR-07)."""
        return dict(self.cleaned_data)

    @staticmethod
    def initial_of(line) -> dict:
        """The form's values for an existing line (the properties as "name: value" lines)."""
        properties = "\n".join(f"{name}: {value}" for name, value in line.properties.items())
        return {
            "category": line.category_id,
            "nature": line.nature,
            "quantity": line.quantity,
            "description": line.description,
            "properties": properties,
        }


class LineEditForm(VersionForm, LineForm):
    """The correction of a line: its fields and the version they were read at."""

    def full_line(self) -> dict:
        fields = super().full_line()
        del fields["version"]
        return fields

    @staticmethod
    def initial_of(line) -> dict:
        return {**LineForm.initial_of(line), "version": line.version}


class BaseLineFormSet(forms.BaseFormSet):
    def filled_lines(self) -> list[dict]:
        """The lines the member filled in (untouched empty rows are ignored)."""
        return [form.line() for form in self if form.has_changed()]


LineFormSet = forms.formset_factory(LineForm, formset=BaseLineFormSet, extra=NEW_OFFER_LINE_ROWS)


class DecisionForm(forms.Form):
    """Acceptance (Yes / No / In progress) and the acceptance details (activity diagram 2)."""

    decision = forms.ChoiceField(
        label="Acceptance",
        choices=[
            (OfferDecision.ACCEPT, "Yes"),
            (OfferDecision.REFUSE, "No"),
            (OfferDecision.PENDING, "In progress"),
        ],
        widget=forms.RadioSelect,
    )
    acceptance_date = forms.DateField(label="Acceptance date", required=False, widget=DATE)
    planned_location = forms.ModelChoiceField(
        label="Planned storage place", queryset=garde_meubles(), required=False
    )
    transport_needed = forms.BooleanField(label="Transport needed", required=False)
    transport_date = forms.DateField(label="Transport date", required=False, widget=DATE)
    carriers = forms.ModelMultipleChoiceField(
        label="Carriers",
        queryset=Carrier.objects.order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    vehicles = forms.ModelMultipleChoiceField(
        label="Vehicles",
        queryset=Vehicle.objects.order_by("plate_number"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )


# ======================================== stock ===============================================


class MoveForm(forms.Form):
    location = forms.ModelChoiceField(label="New place", queryset=garde_meubles())


class TakeBackForm(forms.Form):
    location = forms.ModelChoiceField(
        label="Garde-meuble to go back to",
        queryset=garde_meubles(),
        required=False,
        help_text="May stay empty if there is only one garde-meuble.",
    )


# ======================================== search ==============================================


class SearchForm(forms.Form):
    category = forms.ModelChoiceField(
        label="Category", queryset=Category.objects.order_by("name"), required=False
    )
    keywords = forms.CharField(label="Keywords", required=False)

    def criteria(self, properties) -> dict:
        """The criteria for SearchService; `properties` (the property rows) count when bound."""
        conditions = [row.condition() for row in properties] if properties.is_bound else []
        return {
            "category": self.cleaned_data["category"],
            "keywords": self.cleaned_data["keywords"],
            "properties": [c for c in conditions if c is not None],
        }


class PropertyForm(forms.Form):
    name = forms.CharField(label="Property", required=False)
    operator = forms.ChoiceField(
        label="Operator", choices=[(op, op) for op in OPERATORS], required=False
    )
    value = forms.CharField(label="Value", required=False)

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


PropertyFormSet = forms.formset_factory(PropertyForm, extra=PROPERTY_ROWS)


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
    deposit_date = forms.DateField(label="Hand-over date", required=False, widget=DATE)
    collector = forms.ModelChoiceField(
        label="Collector", queryset=Beneficiary.objects.order_by("name"), required=False
    )


class BiannualSaleForm(RedistributionForm):
    estimated_amount = forms.DecimalField(label="Estimated amount (DT)", required=False)
    obtained_amount = forms.DecimalField(label="Obtained amount (DT)", required=False)
    buyer_name = forms.CharField(label="Buyer", required=False)
    buyer_phone = forms.CharField(label="Buyer's phone", required=False)
    buyer_email = forms.CharField(label="Buyer's email", required=False)


class ConsignmentForm(RedistributionForm):
    shop = forms.ModelChoiceField(
        label="Dépôt-vente", queryset=ConsignmentShop.objects.order_by("name"), required=False
    )
    deposit_date = forms.DateField(label="Deposit date", required=False, widget=DATE)
    estimated_amount = forms.DecimalField(label="Estimated amount (DT)", required=False)


class DirectGiftForm(RedistributionForm):
    requester = forms.ModelChoiceField(
        label="Requester", queryset=Requester.objects.order_by("name"), required=False
    )
    beneficiary = forms.ModelChoiceField(
        label="Beneficiary", queryset=Beneficiary.objects.order_by("name"), required=False
    )
    request_date = forms.DateField(label="Request date", required=False, widget=DATE)
    transport_date = forms.DateField(label="Transport date (if any)", required=False, widget=DATE)
    carriers = forms.ModelMultipleChoiceField(
        label="Carriers",
        queryset=Carrier.objects.order_by("name"),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )
    transport_fields = ("transport_date", "carriers")


# ====================================== statistics ============================================


class StatisticsForm(forms.Form):
    """The year shown, and the parts to print ("select all or part", sequence diagram 5)."""

    year = forms.TypedChoiceField(label="Year", coerce=int)
    parts = forms.MultipleChoiceField(
        label="Parts to print", required=False, widget=forms.CheckboxSelectMultiple
    )

    def __init__(self, *args, years=(), parts=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["year"].choices = [(y, y) for y in years]
        self.fields["parts"].choices = list(parts)


# ===================================== administration =========================================


class RestoreForm(forms.Form):
    confirm = forms.BooleanField(
        label=("I confirm: all the current data will be replaced by the data of this backup."),
        error_messages={"required": "Tick the box to confirm the restore."},
    )


class AccountForm(forms.Form):
    username = forms.CharField(label="Username", max_length=150)
    full_name = forms.CharField(label="Full name", max_length=200)
    password = forms.CharField(label="Password", strip=False, widget=forms.PasswordInput)
    phone = forms.CharField(label="Phone", required=False)
    email = forms.CharField(label="Email", required=False)


class AccountEditForm(forms.Form):
    """An administrator changes an account (CR-09); the username is never changed."""

    full_name = forms.CharField(label="Full name", max_length=200, required=False)
    phone = forms.CharField(label="Phone", max_length=30, required=False)
    email = forms.CharField(label="Email", required=False)
    is_admin = forms.BooleanField(label="Administrator", required=False)


class SetPasswordForm(forms.Form):
    """An administrator sets a new password for an account (CR-09)."""

    password = forms.CharField(label="New password", strip=False, widget=forms.PasswordInput)
    password_again = forms.CharField(
        label="New password again", strip=False, widget=forms.PasswordInput
    )

    def clean(self):
        data = super().clean()
        if data.get("password") != data.get("password_again"):
            self.add_error("password_again", "The two passwords are not the same.")
        return data


class AnnualReportForm(forms.Form):
    """The year of the annual report (CR-10): one of the years that have data."""

    year = forms.TypedChoiceField(label="Year", coerce=int)

    def __init__(self, *args, years=(), **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["year"].choices = [(y, y) for y in years]


# =================================== reference data ===========================================
# The forms of the reference data pages (administrators, CR-06). The rules (a garde-meuble kind,
# no category under its own subcategory) are ReferenceDataService's.


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name", "parent"]
        labels = {"name": "Name", "parent": "Parent category (empty: a main category)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        parents = Category.objects.order_by("name")
        if self.instance.pk is not None:
            parents = parents.exclude(pk=self.instance.pk)
        self.fields["parent"].queryset = parents


class StorageLocationForm(forms.ModelForm):
    class Meta:
        model = StorageLocation
        fields = ["name", "address"]
        labels = {"name": "Name", "address": "Address"}
        widgets = {"address": TEXT_AREA}


class ConsignmentShopForm(forms.ModelForm):
    class Meta:
        model = ConsignmentShop
        fields = ["name", "phone", "email", "address"]
        labels = {"name": "Name", "phone": "Phone", "email": "Email", "address": "Address"}
        widgets = {"address": TEXT_AREA}


class CarrierForm(forms.ModelForm):
    class Meta:
        model = Carrier
        fields = ["name", "phone", "email"]
        labels = {"name": "Name", "phone": "Phone", "email": "Email"}


class VehicleForm(forms.ModelForm):
    class Meta:
        model = Vehicle
        fields = ["plate_number", "type"]
        labels = {"plate_number": "Plate number", "type": "Type (e.g. van, truck)"}


class BeneficiaryForm(forms.ModelForm):
    class Meta:
        model = Beneficiary
        fields = ["name", "phone", "email", "address"]
        labels = {"name": "Name", "phone": "Phone", "email": "Email", "address": "Address"}
        widgets = {"address": TEXT_AREA}


class RequesterForm(forms.ModelForm):
    class Meta:
        model = Requester
        fields = ["name", "kind"]
        labels = {"name": "Name", "kind": "Kind"}


REFERENCE_FORMS = {
    "categories": CategoryForm,
    "storage-places": StorageLocationForm,
    "depot-ventes": ConsignmentShopForm,
    "carriers": CarrierForm,
    "vehicles": VehicleForm,
    "beneficiaries": BeneficiaryForm,
    "requesters": RequesterForm,
}
