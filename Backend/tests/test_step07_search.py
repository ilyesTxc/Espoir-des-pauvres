"""Step 7: SearchService.search (sequence diagram 4), rules decided by the team.

Criteria: an optional category (its subcategories included), keywords looked for in the item
description, and property conditions (name, operator, value) with = < > <= >=. Only the items still
at the association are found (IN_STOCK, RESERVED, AT_CONSIGNMENT); LEFT items never are.
"""

import pytest

from app.enums import ItemStatus
from app.exceptions import InvalidSearchCriteria
from app.models import Category
from app.services import SearchService
from tests.factories import CategoryFactory, ConsignmentShopFactory, ItemFactory

pytestmark = pytest.mark.django_db

search = SearchService()


def refs(items):
    return [item.reference for item in items]


def found(criteria=None):
    return set(refs(search.search(criteria)))


# ================================ what is searched ========================================


def test_no_criteria_gives_every_item_still_present():
    in_stock = ItemFactory()
    reserved = ItemFactory(status=ItemStatus.RESERVED)
    shop = ConsignmentShopFactory()
    at_shop = ItemFactory(status=ItemStatus.AT_CONSIGNMENT, current_location=shop)
    assert found() == {in_stock.reference, reserved.reference, at_shop.reference}


def test_left_items_are_never_found():
    ItemFactory(status=ItemStatus.LEFT, description="kitchen chair", properties={"width": 120})
    kept = ItemFactory(description="kitchen chair", properties={"width": 120})
    assert found() == {kept.reference}
    assert found({"keywords": "chair", "properties": [("width", ">", 100)]}) == {kept.reference}


def test_none_and_an_empty_dictionary_both_mean_no_criteria():
    item = ItemFactory()
    assert refs(search.search()) == refs(search.search(None)) == refs(search.search({}))
    assert found({}) == {item.reference}


def test_nothing_found_gives_an_empty_list():
    ItemFactory(description="kitchen chair")
    assert search.search({"keywords": "piano"}) == []


def test_results_are_sorted_by_category_then_reference():
    chairs, wardrobes = CategoryFactory(name="Chaises"), CategoryFactory(name="Armoires")
    c1 = ItemFactory(category=chairs)
    w1 = ItemFactory(category=wardrobes)
    c2 = ItemFactory(category=chairs)
    w2 = ItemFactory(category=wardrobes)
    assert refs(search.search()) == refs([w1, w2, c1, c2])


# ==================================== category ============================================


def test_category_keeps_only_its_items():
    chairs, tables = CategoryFactory(name="Chairs"), CategoryFactory(name="Tables")
    chair = ItemFactory(category=chairs)
    ItemFactory(category=tables)
    assert found({"category": chairs}) == {chair.reference}


def test_category_includes_its_subcategories_at_any_depth():
    furniture = CategoryFactory(name="Furniture")
    seats = CategoryFactory(name="Seats", parent=furniture)
    stools = CategoryFactory(name="Stools", parent=seats)
    on_top = ItemFactory(category=furniture)
    child = ItemFactory(category=seats)
    grandchild = ItemFactory(category=stools)
    ItemFactory(category=CategoryFactory(name="Clothes"))
    assert found({"category": furniture}) == {
        on_top.reference,
        child.reference,
        grandchild.reference,
    }


def test_a_subcategory_does_not_include_its_parent_or_siblings():
    furniture = CategoryFactory(name="Furniture")
    seats = CategoryFactory(name="Seats", parent=furniture)
    tables = CategoryFactory(name="Tables", parent=furniture)
    seat = ItemFactory(category=seats)
    ItemFactory(category=furniture)
    ItemFactory(category=tables)
    assert found({"category": seats}) == {seat.reference}


def test_category_can_be_given_by_its_id():
    chairs = CategoryFactory()
    chair = ItemFactory(category=chairs)
    ItemFactory()
    assert found({"category": chairs.pk}) == {chair.reference}


def test_a_cycle_of_categories_does_not_loop_forever():
    a = CategoryFactory(name="A")
    b = CategoryFactory(name="B", parent=a)
    a.parent = b
    a.save()
    item_a, item_b = ItemFactory(category=a), ItemFactory(category=b)
    assert found({"category": a}) == {item_a.reference, item_b.reference}


# ==================================== keywords ============================================


def test_keyword_is_looked_for_in_the_description_ignoring_case():
    chair = ItemFactory(description="Kitchen CHAIR - beech wood")
    ItemFactory(description="wardrobe")
    assert found({"keywords": "chair"}) == {chair.reference}
    assert found({"keywords": "Beech"}) == {chair.reference}


def test_pending_question_every_keyword_must_appear():
    # TODO(question): is one of the keywords enough? Until the team answers, all must appear.
    both = ItemFactory(description="kitchen chair, red")
    ItemFactory(description="kitchen table, red")
    ItemFactory(description="garden chair")
    assert found({"keywords": "chair red"}) == {both.reference}


def test_keywords_are_not_looked_for_in_the_category_name():
    ItemFactory(category=CategoryFactory(name="Chairs"), description="beech, four legs")
    assert found({"keywords": "chairs"}) == set()


# =================================== properties ===========================================


@pytest.mark.parametrize(
    ("op", "expected"),
    [
        ("=", {100}),
        ("<", {80}),
        (">", {120}),
        ("<=", {80, 100}),
        (">=", {100, 120}),
    ],
)
def test_each_operator_compares_numbers(op, expected):
    by_width = {w: ItemFactory(properties={"width": w}) for w in (80, 100, 120)}
    result = found({"properties": [("width", op, 100)]})
    assert result == {by_width[w].reference for w in expected}


def test_whole_and_decimal_numbers_are_compared_together():
    whole = ItemFactory(properties={"width": 100})
    decimal = ItemFactory(properties={"width": 99.5})
    assert found({"properties": [("width", "=", 100.0)]}) == {whole.reference}
    assert found({"properties": [("width", "<", 100)]}) == {decimal.reference}


def test_equal_on_text():
    wood = ItemFactory(properties={"material": "Bois"})
    ItemFactory(properties={"material": "metal"})
    assert found({"properties": [("material", "=", "Bois")]}) == {wood.reference}


def test_pending_question_equal_on_text_is_exact():
    # TODO(question): ignore the case? Until the team answers, "Bois" is not "bois".
    ItemFactory(properties={"material": "Bois"})
    assert found({"properties": [("material", "=", "bois")]}) == set()


def test_pending_question_a_number_stored_as_text_is_not_a_number():
    # TODO(question): should "120" (or "1,5") stored as text count as a number? Not until answered.
    ItemFactory(properties={"width": "120"})
    ItemFactory(properties={"width": "1,5"})
    assert found({"properties": [("width", ">", 100)]}) == set()
    assert found({"properties": [("width", "=", 120)]}) == set()


def test_equal_does_not_mix_true_and_one():
    folding = ItemFactory(properties={"folding": True})
    one = ItemFactory(properties={"folding": 1})
    assert found({"properties": [("folding", "=", True)]}) == {folding.reference}
    assert found({"properties": [("folding", "=", 1)]}) == {one.reference}


def test_every_property_condition_must_hold():
    medium = ItemFactory(properties={"width": 120, "height": 80})
    ItemFactory(properties={"width": 120, "height": 200})
    ItemFactory(properties={"width": 300, "height": 80})
    conditions = [("width", ">=", 100), ("width", "<=", 150), ("height", "<", 100)]
    assert found({"properties": conditions}) == {medium.reference}


def test_all_criteria_together():
    chairs = CategoryFactory(name="Chairs")
    wanted = ItemFactory(category=chairs, description="kitchen chair", properties={"width": 50})
    ItemFactory(category=chairs, description="kitchen chair", properties={"width": 30})
    ItemFactory(category=chairs, description="garden chair", properties={"width": 50})
    ItemFactory(description="kitchen chair", properties={"width": 50})
    criteria = {"category": chairs, "keywords": "kitchen", "properties": [("width", ">", 40)]}
    assert refs(search.search(criteria)) == [wanted.reference]


# =================================== edge cases ===========================================


@pytest.mark.parametrize("keywords", ["", "   ", "\t\n"])
def test_a_blank_keyword_means_no_keyword(keywords):
    a, b = ItemFactory(description="chair"), ItemFactory(description="")
    assert found({"keywords": keywords}) == {a.reference, b.reference}


def test_an_item_without_the_property_does_not_match_and_raises_nothing():
    with_width = ItemFactory(properties={"width": 120})
    ItemFactory(properties={"height": 120})
    ItemFactory(properties={})
    assert found({"properties": [("width", ">", 100)]}) == {with_width.reference}
    assert found({"properties": [("colour", "=", "red")]}) == set()


def test_a_value_that_is_not_a_number_does_not_match_a_comparison():
    ItemFactory(properties={"width": "large"})
    ItemFactory(properties={"width": None})
    ItemFactory(properties={"width": True})
    number = ItemFactory(properties={"width": 120})
    assert found({"properties": [("width", ">", 100)]}) == {number.reference}


@pytest.mark.parametrize("op", ["!=", "==", "=>", "<>", "like", "", " >", None, 1])
def test_an_unknown_operator_is_a_clear_error(op):
    ItemFactory(properties={"width": 120})
    with pytest.raises(InvalidSearchCriteria) as error:
        search.search({"properties": [("width", op, 100)]})
    assert "Unknown operator" in str(error.value)
    assert "= < > <= >=" in str(error.value)


def test_the_criteria_are_checked_even_when_there_is_no_item():
    with pytest.raises(InvalidSearchCriteria):
        search.search({"properties": [("width", "!=", 100)]})


@pytest.mark.parametrize("value", ["large", "100", "", None, True, [100], float("nan")])
def test_a_comparison_needs_a_number(value):
    # TODO(question): compare text alphabetically instead? Until the team answers, an error.
    with pytest.raises(InvalidSearchCriteria) as error:
        search.search({"properties": [("width", ">", value)]})
    assert "needs a number" in str(error.value)


def test_an_unknown_category_is_an_error():
    # TODO(question): or an empty result? Until the team answers, an error.
    ItemFactory()
    with pytest.raises(InvalidSearchCriteria, match="Unknown category"):
        search.search({"category": 999_999})
    with pytest.raises(InvalidSearchCriteria, match="Unknown category"):
        search.search({"category": Category(name="never saved")})
    deleted = CategoryFactory()
    deleted_pk = deleted.pk
    deleted.delete()
    with pytest.raises(InvalidSearchCriteria, match="Unknown category"):
        search.search({"category": deleted_pk})


@pytest.mark.parametrize("category", ["Chairs", True, 1.0])
def test_a_category_that_is_neither_a_category_nor_an_id_is_an_error(category):
    with pytest.raises(InvalidSearchCriteria, match="Unknown category"):
        search.search({"category": category})


def test_an_unknown_criterion_is_an_error():
    with pytest.raises(InvalidSearchCriteria, match="Unknown criteria"):
        search.search({"colour": "red"})


@pytest.mark.parametrize(
    "properties",
    [
        "width > 100",
        {"width": (">", 100)},
        [("width", ">")],
        [("width", ">", 100, "cm")],
        [("", ">", 100)],
        [("  ", ">", 100)],
        [(None, ">", 100)],
    ],
)
def test_a_malformed_property_condition_is_an_error(properties):
    with pytest.raises(InvalidSearchCriteria):
        search.search({"properties": properties})


@pytest.mark.parametrize("criteria", ["chair", ["chair"], 42])
def test_criteria_that_are_not_a_dictionary_are_an_error(criteria):
    with pytest.raises(InvalidSearchCriteria):
        search.search(criteria)


@pytest.mark.parametrize("keywords", [["chair"], 42])
def test_keywords_that_are_not_text_are_an_error(keywords):
    with pytest.raises(InvalidSearchCriteria, match="keywords"):
        search.search({"keywords": keywords})


def test_the_error_is_a_value_error():
    assert issubclass(InvalidSearchCriteria, ValueError)


def test_searching_changes_nothing():
    item = ItemFactory(properties={"width": 120})
    search.search({"keywords": "chair", "properties": [("width", ">", 100)]})
    item.refresh_from_db()
    assert item.status == ItemStatus.IN_STOCK
    assert list(item.history()) == []


# ============================== narrowing the results (Step 20) ===========================


def test_results_are_narrowed_to_a_place_and_a_status():
    shop = ConsignmentShopFactory()
    here = ItemFactory(current_location=shop, status=ItemStatus.RESERVED, properties={"w": 2})
    other_status = ItemFactory(current_location=shop, properties={"w": 2})
    elsewhere = ItemFactory(status=ItemStatus.RESERVED, properties={"w": 2})
    ItemFactory(current_location=shop, status=ItemStatus.RESERVED, properties={"w": 0})
    for criteria in (None, {"properties": [("w", ">", 0)]}):
        results = search.search(criteria)
        both = results.narrowed(place=shop.pk, status=ItemStatus.RESERVED)
        assert here in both and other_status not in both and elsewhere not in both
        assert here in results.narrowed(place=shop.pk) and other_status in results.narrowed(
            place=shop.pk
        )
        assert elsewhere in results.narrowed(status=ItemStatus.RESERVED)
    wide = search.search({"properties": [("w", ">", 1)]}).narrowed(
        place=shop.pk, status=ItemStatus.RESERVED
    )
    assert refs(wide) == [here.reference] and len(wide) == 1 and refs(wide[:50]) == refs(wide)


def test_narrowing_leaves_the_results_as_they_were_and_reads_nothing(django_assert_num_queries):
    ItemFactory()
    results = search.search()
    with django_assert_num_queries(0):
        results.narrowed(place=999999)
        same = results.narrowed()
    assert same == results and len(results.narrowed(place=999999)) == 0 and len(results) == 1


def test_narrowing_never_brings_back_an_item_that_left():
    ItemFactory(status=ItemStatus.LEFT)
    assert len(search.search().narrowed(status=ItemStatus.LEFT)) == 0
