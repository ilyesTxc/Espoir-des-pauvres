"""Business service: the reference data of the application (F5.4 "Application settings", US18,
US27): categories (with subcategories), storage places (garde-meubles), dépôt-ventes, carriers,
vehicles, beneficiaries and requesters.

Team decision of 2026-11-29 (CR-06): administrators only. An element still used (an item, an offer
line, a transport, a redistribution... refers to it) is never deleted.
"""

from __future__ import annotations

from dataclasses import dataclass

from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, transaction
from django.db.models.deletion import ProtectedError, RestrictedError

from app.enums import LocationKind
from app.exceptions import ReferenceInUse
from app.models import (
    Beneficiary,
    Carrier,
    Category,
    ConsignmentShop,
    Requester,
    StorageLocation,
    Vehicle,
)
from app.permissions import require_admin

ACTION = "manage the reference data"


@dataclass(frozen=True)
class Kind:
    """One list of reference data: its address key, its titles and its elements."""

    key: str
    title: str  # plural, for the page
    singular: str
    model: type[models.Model]

    def elements(self):
        """The elements of this list (the garde-meubles exclude the dépôt-ventes)."""
        if self.model is StorageLocation:
            return StorageLocation.objects.filter(
                kind=LocationKind.GARDE_MEUBLE, consignmentshop__isnull=True
            ).order_by("name", "pk")
        order = "plate_number" if self.model is Vehicle else "name"
        return self.model.objects.order_by(order, "pk")


KINDS = {
    kind.key: kind
    for kind in (
        Kind("categories", "Categories", "category", Category),
        Kind("storage-places", "Storage places (garde-meubles)", "storage place", StorageLocation),
        Kind("depot-ventes", "Dépôt-ventes", "dépôt-vente", ConsignmentShop),
        Kind("carriers", "Carriers", "carrier", Carrier),
        Kind("vehicles", "Vehicles", "vehicle", Vehicle),
        Kind("beneficiaries", "Beneficiaries", "beneficiary", Beneficiary),
        Kind("requesters", "Requesters", "requester", Requester),
    )
}


class ReferenceDataService:
    """Business service: list, create, change and delete the reference data (administrators)."""

    def kind(self, key: str) -> Kind:
        """The list named `key` ("carriers"...). Raises KeyError for an unknown list."""
        return KINDS[key]

    def elements(self, actor, kind: Kind):
        require_admin(actor, ACTION)
        return kind.elements()

    def get(self, actor, kind: Kind, pk) -> models.Model:
        """One element of the list. Raises PermissionDenied and model.DoesNotExist."""
        require_admin(actor, ACTION)
        return kind.elements().get(pk=pk)

    def save(self, actor, element: models.Model) -> models.Model:
        """Create or change an element after checking it (Django's ValidationError). A storage
        place is a garde-meuble, a dépôt-vente a DEPOT_VENTE place; a category cannot be put
        under itself or under one of its own subcategories."""
        require_admin(actor, ACTION)
        if isinstance(element, ConsignmentShop):
            element.kind = LocationKind.DEPOT_VENTE
        elif isinstance(element, StorageLocation):
            element.kind = LocationKind.GARDE_MEUBLE
        if isinstance(element, Category):
            _check_parent(element)
        element.full_clean()
        element.save()
        return element

    def usage(self, element: models.Model) -> list[str]:
        """What still refers to the element, e.g. ["3 items", "1 offer line"]; empty if unused.
        Every relation counts (also those of a parent model: a dépôt-vente is a place)."""
        found = []
        for meta in [element._meta, *(parent._meta for parent in element._meta.get_parent_list())]:
            for relation in meta.related_objects:
                if relation.one_to_one and relation.field.remote_field.parent_link:
                    continue  # the dépôt-vente row of a place is the element itself
                count = relation.related_model._base_manager.filter(
                    **{relation.field.name: element.pk}
                ).count()
                if count:
                    rel_meta = relation.related_model._meta
                    name = rel_meta.verbose_name if count == 1 else rel_meta.verbose_name_plural
                    found.append(f"{count} {name}")
        return found

    def delete(self, actor, kind: Kind, pk) -> None:
        """Delete an unused element. Raises PermissionDenied, model.DoesNotExist and
        ReferenceInUse (nothing is deleted)."""
        element = self.get(actor, kind, pk)
        with transaction.atomic():
            usage = self.usage(element)
            if usage:
                raise ReferenceInUse(str(element), usage)
            try:
                element.delete()
            except (ProtectedError, RestrictedError, IntegrityError):  # used meanwhile
                usage = self.usage(element) or ["another record"]
                raise ReferenceInUse(str(element), usage) from None

    def category_rows(self, actor) -> list[tuple[Category, str]]:
        """Every category with its full path ("Furniture > Chairs"), sorted by path."""
        require_admin(actor, ACTION)
        categories = {c.pk: c for c in Category.objects.all()}
        rows = [(category, _path(category, categories)) for category in categories.values()]
        return sorted(rows, key=lambda row: row[1].lower())


def _path(category: Category, categories: dict) -> str:
    names, seen, current = [], set(), category
    while current is not None and current.pk not in seen:
        seen.add(current.pk)
        names.append(current.name)
        current = categories.get(current.parent_id)
    return " > ".join(reversed(names))


def _check_parent(category: Category) -> None:
    parent, seen = category.parent, set()
    while parent is not None and parent.pk not in seen:
        if category.pk is not None and parent.pk == category.pk:
            raise ValidationError(
                {"parent": "A category cannot be under itself or one of its subcategories."}
            )
        seen.add(parent.pk)
        parent = parent.parent
