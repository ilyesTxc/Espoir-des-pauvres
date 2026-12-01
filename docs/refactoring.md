# Refactoring (Step 16)

Step 3 of the work plan of the README. The behaviour does not change: the same 910 tests pass (2 skipped,
the concurrency tests on SQLite) before and after, and no test was changed. `pytest -q` was run after each
correction below.

## Measures (radon 6.0.1, in `Backend/`)

**Cyclomatic complexity, `radon cc app -s -n C`** (rank C or worse):

| Function | Before | After |
| --- | --- | --- |
| `SearchService._property_conditions` (search_service.py) | C (12) | A (4); the check of one condition is `_checked_condition`, B (9) |
| `OfferService._find_or_create_donor` (offer_service.py) | C (16) | A (4); plus `_check_donor` B (6) and `_complete_donor` B (6) |
| `search` (views/search.py) | C (12) | B (7) |
| `offer_new` (views/offers.py) | C (12) | B (6) |
| **Functions of rank C or worse** | **4** | **0** |
| Average complexity (`radon cc app -s -a`) | A (2.48) | A (2.38) |

**Maintainability index, `radon mi app -s`** (all files rank A before and after; the lowest ones):

| File | Before | After |
| --- | --- | --- |
| `services/pdf_service.py` | 39.73 | 53.91 |
| `services/pdf_layout.py` (new) | - | 52.91 |
| `views/offers.py` | 48.35 | 52.26 |
| `services/statistics_service.py` | 51.61 | 59.17 |
| `services/statistics_tables.py` (new) | - | 67.72 |
| `views/search.py` | 74.14 | 79.98 |
| `services/offer_service.py` | 60.79 | 62.89 |
| `views/pdf.py` | 69.50 | 72.68 |
| `views/stock.py` | 65.07 | 66.98 |
| `forms.py` | 52.84 | 49.79 (it now holds the reading of the forms, taken from the views) |

## Smells found (before the change) and corrections

| # | Smell | Where (before) | Kind |
| --- | --- | --- | --- |
| S1 | Method too complex | `app/services/search_service.py:80` `_property_conditions` | complexity C (12) |
| S2 | Method too long and too complex | `app/services/offer_service.py:117` `_find_or_create_donor` | complexity C (16), 31 lines |
| S3 | Logic in a view, too complex | `app/views/search.py:13` `search` | complexity C (12) |
| S4 | View too complex | `app/views/offers.py:40` `offer_new` | complexity C (12) |
| S5 | Duplicated code | `app/models/item.py:13`, `app/models/redistribution.py:17`, `app/models/offer.py:19` (3 copies of `_require_active_member`); `app/services/offer_service.py:39,73,81`, `app/services/redistribution_service.py:74` (4 inline copies) | same rule 7 times |
| S6 | Duplicated code | `app/views/offers.py:126` and `app/views/pdf.py:68` (`_offer`), `app/views/stock.py:71` and `app/views/pdf.py:45` (item), `app/views/redistributions.py:71` and `app/views/pdf.py:61` (redistribution) | "object or 404" 6 times |
| S7 | Magic numbers | "7 days" in `app/views/offers.py:27`, `app/views/redistributions.py:57`, `app/templates/offers/detail.html:67`, `app/templates/redistributions/new.html:13`, `app/services/statistics_service.py:288`, `app/models/order.py:173`, `app/management/commands/expire_orders.py:10`; `extra=5` `app/forms.py:106`, `extra=3` `app/forms.py:195` | the value is `clock.LINK_VALIDITY` |
| S8 | Business logic in a view | `app/views/offers.py:161-162` (`in_progress`, `can_receive`) | rules of the offer computed by the view |
| S9 | Bad names | `app/views/confirmation.py:58` (`links` is the ConfirmationService), `app/messages.py:54,60,69,75` (`t`), `app/services/statistics_service.py:283` (`o`), `app/services/pdf_service.py:258,474` (`r`) | one letter or misleading |
| S10 | Class/module doing too much | `app/services/pdf_service.py` (509 lines, maintainability 39.7): A4 layout primitives and the documents of the association | two responsibilities |
| S11 | Class doing too much | `app/services/statistics_service.py:266-343` (`StatisticsService`): computes the figures and lays them out as tables (titles, column names, number formats) | two responsibilities |
| - | Unused imports | none: `ruff check` (rule F401) was already clean | - |

### S1 - `_property_conditions` too complex

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| A loop that checks the list, each condition's shape, name, operator and value, and builds the list | 5 checks in one loop: complexity 12 | The method checks the list; `_checked_condition(condition)` checks one condition | Each function does one thing; the messages and their order are the same |

```python
# before
conditions = []
for condition in properties:
    if not isinstance(condition, (list, tuple)) or len(condition) != 3:
        raise InvalidSearchCriteria(...)
    name, op, value = condition
    if not isinstance(name, str) or not name.strip():
        raise InvalidSearchCriteria(...)
    ...
    conditions.append((name.strip(), op, value))
return conditions
```
```python
# after
return [_checked_condition(condition) for condition in properties]


def _checked_condition(condition) -> tuple[str, str, object]:
    """One (name, operator, value) condition, checked; the name without its spaces."""
    ...
    return name.strip(), op, value
```

### S2 - `_find_or_create_donor` too long

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| One method reads the fields, validates them, finds the donor, creates it or fills its blanks | 31 lines, complexity 16, three jobs | `_find_or_create_donor` (read, find or create), `_check_donor` (required name and phone, valid email), `_complete_donor` (fill blanks) | Each rule can be read alone; same errors, same saved fields |

```python
# before
name = (data.get("name") or "").strip()
phone = (data.get("phone") or "").strip()
email = (data.get("email") or "").strip()
errors = {}
if not name: ...
address = (data.get("address") or "").strip()
...
changed = []
if address and not donor.address:
    donor.address = address
    changed.append("address")
if email and not donor.email: ...
```
```python
# after
fields = {key: (data.get(key) or "").strip() for key in DONOR_KEYS}
cls._check_donor(fields)
donor = Donor.objects.filter(phone=fields["phone"]).order_by("pk").first()
if donor is None:
    return Donor.objects.create(**fields)
cls._complete_donor(donor, fields)
return donor
```

### S3 - the search view builds the criteria

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| The view decides which rows count and builds the criteria dictionary | Form reading inside the view, complexity 12 | `SearchForm.criteria(properties)` builds the criteria; `_property_rows(query)` binds the rows only when sent | The view only reads the request, calls the service and renders |

```python
# before
with_rows = "p-TOTAL_FORMS" in request.GET
properties = PropertyFormSet(request.GET if with_rows else None, prefix="p")
if sent and form.is_valid() and (not with_rows or properties.is_valid()):
    conditions = [p.condition() for p in properties] if with_rows else []
    criteria = {"category": ..., "keywords": ..., "properties": [c for c in conditions if c is not None]}
```
```python
# after
properties = _property_rows(request.GET)
if sent and form.is_valid() and (not properties.is_bound or properties.is_valid()):
    results = SearchService().search(form.criteria(properties))
```

### S4 - `offer_new` too complex

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| Comprehensions in the call to the service filter the donor fields and the filled lines | Form details inside the view, complexity 12 | `DonorForm.donor_data()` and `LineFormSet.filled_lines()` (a `BaseLineFormSet`) | The form knows its own fields; the view reads like the sequence diagram |

```python
# before
OfferService().create_offer(
    request.member,
    {k: v for k, v in donor.cleaned_data.items() if v},
    [line.line() for line in lines if line.has_changed()],
    ...
```
```python
# after
OfferService().create_offer(request.member, donor.donor_data(), lines.filled_lines(), ...)
```

### S5 - the "active member" rule copied 7 times

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| `_require_active_member` in 3 models and `if member is None or not member.is_active: raise PermissionDenied(...)` in 4 service methods | Same rule and message 7 times; a change would be missed somewhere | `app/permissions.py`: `require_active_member(member)`, used everywhere | One place for the rule; same exception, same message |

```python
# before (item.py, offer.py, redistribution.py, and inline in the services)
def _require_active_member(member) -> None:
    if member is None or not getattr(member, "is_active", False):
        raise PermissionDenied("An active member is required.")
```
```python
# after
from app.permissions import require_active_member
require_active_member(member)
```
`app/views/access.py` keeps its own test: it redirects to the login page instead of raising.

### S6 - "object or 404" copied in the views

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| `_offer` in two views, the item and the redistribution lookups written twice | 6 copies of try / except DoesNotExist / Http404 | `app/views/lookups.py`: `offer_or_404`, `item_or_404`, `redistribution_or_404` | One place; same 404 pages |

```python
# before (views/pdf.py)
try:
    item = StockService().get_item(reference)
except Item.DoesNotExist:
    raise Http404("Unknown item.") from None
```
```python
# after
item = item_or_404(reference)
```

### S7 - the magic number 7

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| "7 days" written in 7 texts while the rule is `clock.LINK_VALIDITY` | Changing the validity would leave wrong texts | Texts use `LINK_VALIDITY.days`; the templates use `{{ link_days }}` (new context processor `app.context_processors.link_validity`); `NEW_OFFER_LINE_ROWS = 5`, `PROPERTY_ROWS = 3` | One value; the texts shown stay exactly the same ("7 days") |

```python
# before
OfferDecision.ACCEPT: "Offer accepted: the confirmation links are sent (7 days).",
```
```python
# after
OfferDecision.ACCEPT: (
    f"Offer accepted: the confirmation links are sent ({LINK_VALIDITY.days} days)."
),
```
```html
<!-- before -->(valid 7 days)   <!-- after -->(valid {{ link_days }} days)
```

### S8 - rules of the offer in the view

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| The offer sheet computed `status == IN_PROGRESS` and `status == CONFIRMED and not transport_needed` | The view repeated the rules of `Offer.add_line` / `accept` / `receive` | `OfferService.can_decide(offer)` and `OfferService.can_confirm_receipt(offer)` | The business rules stay in the service layer, next to `confirm_receipt` |

```python
# before
"in_progress": offer.status == OfferStatus.IN_PROGRESS,
"can_receive": offer.status == OfferStatus.CONFIRMED and not offer.transport_needed,
```
```python
# after
"in_progress": OfferService().can_decide(offer),
"can_receive": OfferService().can_confirm_receipt(offer),
```

### S9 - bad names

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| `links = ConfirmationService()`; `t = _texts()`; `o = self.offers_received(year)`; `r = redistribution.specific()` | One letter, or a name that says something else (`links` is a service) | `service`, `texts`, `offers`, `redistribution` | Readable without looking at the assignment |

```python
# before
links = ConfirmationService()
confirmation = links.load(token)
```
```python
# after
service = ConfirmationService()
confirmation = service.load(token)
```

### S10 - `pdf_service.py` does two jobs

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| 509 lines: styles, page header/footer, text/table helpers, and the 7 documents | Layout and documents mixed, maintainability 39.7 | `app/services/pdf_layout.py`: `STYLES`, `Document`, `text`, `cell`, `facts`, `table`; `pdf_service.py` keeps the documents and uses `layout.` | The documents read as content; the layout can change alone. Same PDF output |

```python
# before (pdf_service.py)
class _Document: ...
def _text(value) -> str: ...
def _table(headers, rows, fractions=None): ...
doc = _Document(f"Tracking sheet - offer {offer.reference}")
```
```python
# after
from app.services import pdf_layout as layout
doc = layout.Document(f"Tracking sheet - offer {offer.reference}")
```

### S11 - `StatisticsService` computes and lays out

| Before | Problem | After | Why |
| --- | --- | --- | --- |
| `sections` and seven `_..._table` methods (titles, column names, "DT" and "%" formats) inside the service that computes the figures | Two reasons to change in one class | `app/services/statistics_tables.py`: `PARTS` and `StatisticsTables(figures)`; `StatisticsService.sections` delegates; `PARTS` still importable from `statistics_service` | Figures and presentation apart; same tables |

```python
# before
def sections(self, year, parts=None):
    builders = {"offers": self._offers_table, ...}
    return [(PARTS[p], *builders[p](year)) for p in parts]
```
```python
# after
def sections(self, year: int, parts=None):
    return StatisticsTables(self).sections(year, parts)
```

## Not changed on purpose

- The column widths of the PDF tables (`[0.18, 0.2, ...]`): layout values local to each table, already next to
  their headers.
- `app/views/offers.py` `_details` and `app/views/redistributions.py` `_record` (they turn the form into the
  service's input and plan the transport in the same transaction): moving them would change the services' API.
- The remaining B-rank functions (e.g. `confirmation_view`, `_summary`, `Offer.accept`): readable, each one
  follows a diagram step by step.
