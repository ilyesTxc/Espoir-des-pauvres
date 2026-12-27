from __future__ import annotations

import operator
from collections.abc import Sequence
from decimal import Decimal
from functools import cached_property

from app.enums import ItemStatus
from app.exceptions import InvalidSearchCriteria
from app.models import Category, Item

CRITERIA_KEYS = {"category", "keywords", "properties"}
# The items still at the association: in stock, reserved for a redistribution, or at a
# dépôt-vente (counted as a departure but still searchable). LEFT items are never found.
PRESENT = (ItemStatus.IN_STOCK, ItemStatus.RESERVED, ItemStatus.AT_CONSIGNMENT)
OPERATORS = {
    "=": operator.eq,
    "<": operator.lt,
    ">": operator.gt,
    "<=": operator.le,
    ">=": operator.ge,
}


class SearchResults(Sequence):
    """The items found, read from the database only when used: one page of results reads only
    its own rows (except with property conditions, compared in Python). Equal to the list of
    the same items."""

    def __init__(self, items, conditions):
        self._items = items
        self._conditions = conditions

    @cached_property
    def _found(self):
        if not self._conditions:
            return self._items
        return [i for i in self._items if all(_matches(i, *c) for c in self._conditions)]

    @cached_property
    def _length(self) -> int:
        return len(self._found) if self._conditions else self._items.count()

    def __len__(self) -> int:
        return self._length

    def __getitem__(self, index):
        found = self._found[index]
        return list(found) if isinstance(index, slice) else found

    def __iter__(self):
        return iter(self._found)

    def __eq__(self, other):
        if not isinstance(other, (list, SearchResults)):
            return NotImplemented
        return list(self) == list(other)


class SearchService:
    """Business service: search the items by category, keywords and properties (sequence
    diagram 4).

    # TODO(question): the reference only says `search(criteria)`; the shape of the criteria
    # below (a dictionary with `category`, `keywords`, `properties`) is ours.
    """

    def search(self, criteria: dict | None = None) -> SearchResults:
        """The items still at the association that match every criterion, by category then
        reference (sequence 4). No criterion: every item still present.

        `criteria` is a dictionary; each key is optional:
        - `category`: a Category or its id. Its subcategories (at any depth) are included.
        - `keywords`: text; each word is looked for in the description of the item (case does
          not matter). Blank text means no keyword.
        - `properties`: a list of (name, operator, value), e.g. ("width", ">", 100). Operators:
          = < > <= >=. An item without the property does not match.

        Every criterion is checked before searching. Raises InvalidSearchCriteria (unknown
        criterion or category, unknown operator, malformed property condition, or < > <= >=
        with a value that is not a number).
        """
        if criteria is None:
            criteria = {}
        if not isinstance(criteria, dict):
            raise InvalidSearchCriteria("The criteria are a dictionary.")
        unknown = set(criteria) - CRITERIA_KEYS
        if unknown:
            raise InvalidSearchCriteria(f"Unknown criteria: {sorted(unknown)}")
        words = self._keywords(criteria.get("keywords"))
        conditions = self._property_conditions(criteria.get("properties"))
        category = criteria.get("category")
        categories = None if category is None else self._category_and_below(category)

        items = Item.objects.filter(status__in=PRESENT)
        if categories is not None:
            items = items.filter(category_id__in=categories)
        # TODO(question): must every keyword appear (current) or is one of them enough?
        for word in words:
            items = items.filter(description__icontains=word)
        items = items.select_related("category", "current_location").order_by(
            "category__name", "reference"
        )
        return SearchResults(items, conditions)

    # --- checking the criteria -----------------------------------------------------------

    @staticmethod
    def _keywords(keywords) -> list[str]:
        if keywords is None:
            return []
        if not isinstance(keywords, str):
            raise InvalidSearchCriteria("The keywords are text.")
        return keywords.split()

    @staticmethod
    def _property_conditions(properties) -> list[tuple[str, str, object]]:
        if properties is None:
            return []
        if not isinstance(properties, (list, tuple)):
            raise InvalidSearchCriteria("The properties are a list of (name, operator, value).")
        return [_checked_condition(condition) for condition in properties]

    @staticmethod
    def _category_and_below(category) -> set[int]:
        """The id of the category and of all its subcategories, at any depth."""
        # TODO(question): an unknown category is an error now. Should it give an empty result?
        pk = category.pk if isinstance(category, Category) else category
        if isinstance(pk, bool) or not isinstance(pk, int):
            raise InvalidSearchCriteria("Unknown category.")
        if not Category.objects.filter(pk=pk).exists():
            raise InvalidSearchCriteria("Unknown category.")
        found, level = {pk}, {pk}
        while level:  # one query per level; `- found` stops on a cycle of categories
            level = (
                set(Category.objects.filter(parent_id__in=level).values_list("pk", flat=True))
                - found
            )
            found |= level
        return found


# --- comparing the properties ----------------------------------------------------------------


def _checked_condition(condition) -> tuple[str, str, object]:
    """One (name, operator, value) condition, checked; the name without its spaces."""
    if not isinstance(condition, (list, tuple)) or len(condition) != 3:
        raise InvalidSearchCriteria(
            f"A property condition is (name, operator, value), not {condition!r}."
        )
    name, op, value = condition
    if not isinstance(name, str) or not name.strip():
        raise InvalidSearchCriteria("A property condition needs the name of the property.")
    if not isinstance(op, str) or op not in OPERATORS:
        raise InvalidSearchCriteria(f"Unknown operator {op!r}: use one of {' '.join(OPERATORS)}.")
    # TODO(question): < > <= >= with a value that is not a number (e.g. "large") is an
    # error now. Should it compare text alphabetically instead?
    if op != "=" and _number(value) is None:
        raise InvalidSearchCriteria(f"The operator {op} needs a number, not {value!r}.")
    return name.strip(), op, value


def _number(value) -> Decimal | None:
    """The value as a number, or None. Only real numbers count: never a bool, never text.

    TODO(question): should a number stored as text ("120", or "1,5" with a decimal comma) count
    as a number? Today it does not, so {"width": "120"} never matches ("width", ">", 100).
    """
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    number = Decimal(str(value))
    return number if number.is_finite() else None


def _matches(item: Item, name: str, op: str, value) -> bool:
    properties = item.properties if isinstance(item.properties, dict) else {}
    # TODO(question): property names are matched exactly ("width" is not "Width").
    if name not in properties:
        return False
    actual = properties[name]
    left, right = _number(actual), _number(value)
    if left is not None and right is not None:
        return OPERATORS[op](left, right)
    if op == "=":
        # TODO(question): `=` on text is exact now ("Bois" is not "bois"). Ignore the case?
        return type(actual) is type(value) and actual == value  # True is not 1
    return False  # < > <= >= on a value that is not a number
