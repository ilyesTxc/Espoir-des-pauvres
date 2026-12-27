# Étape 3: refactoring

The generated code was read module by module for code smells, then for modularity (shared client,
hooks, components) and encapsulation (no business rule in the front end or the API views, no model
access from the API). Behaviour is unchanged: the same tests passed before and after.

## Smells found and corrected

| # | Smell | Where | Correction |
| --- | --- | --- | --- |
| 1 | The API imported models, only to test a type | `api/redistributions.py`, `api/confirmation.py` | Ask the service; a test forbids the import |
| 2 | Dispatch on a class name written as text | `api/redistributions.py` | Dispatch on `RedistributionDestination` |
| 3 | A conditional `lambda` hiding two different row shapes | `api/administration.py` | Two explicit branches |
| 4 | Nested conditional expression, widget found by its class name | `api/administration.py` | `_field_type()` with `isinstance` |
| 5 | The same state, change handler and submit handler written in each form | 7 front-end files | `lib/useFields.ts` |
| 6 | A status badge built by hand | `pages/admin/Accounts.tsx` | `<Badge>` as everywhere else |

### 1 and 2. The API goes through the services

Before:

```python
from app.models.consignment_deposit import ConsignmentDeposit

match type(r).__name__:
    case "GardeMeubleDeparture":
        ...
    case "ConsignmentDeposit":
        ...
at_shop = isinstance(found, ConsignmentDeposit) and found.is_current()
```

After:

```python
match RedistributionService().destination(r):
    case RedistributionDestination.GARDE_MEUBLE:
        ...
    case RedistributionDestination.DEPOT_VENTE:
        ...
at_shop = destination == RedistributionDestination.DEPOT_VENTE and found.is_current()
```

`tests/api/test_architecture.py` fails if a module of `app/api/` imports `app.models`.

### 3. Two row shapes, said plainly

Before:

```python
pair = (lambda row: row) if kind.key == "categories" else (lambda row: (row, str(row)))
return {**paginate(request, rows, lambda row: _element(pair(row)[0], kind, pair(row)[1])), ...}
```

After:

```python
# The categories come as (element, name with its parents), the other lists as elements.
if kind.key == "categories":
    rows = service.category_rows(request.member)
    page = paginate(request, rows, lambda row: _element(row[0], kind, row[1]))
else:
    rows = service.elements(request.member, kind)
    page = paginate(request, rows, lambda element: _element(element, kind))
```

### 4. Type of a field

Before:

```python
widget = type(field.widget).__name__
"type": "select" if choices is not None else "textarea" if widget == "Textarea" else "text",
```

After:

```python
def _field_type(field) -> str:
    if hasattr(field, "choices"):
        return "select"
    return "textarea" if isinstance(field.widget, forms.Textarea) else "text"
```

### 5. One hook for the forms

Before (in each form):

```tsx
const [values, setValues] = useState(EMPTY);
const send = (event: FormEvent) => {
  event.preventDefault();
  change.submit(values);
};
<TextField value={values[name]} onChange={(e) => setValues({ ...values, [name]: e.target.value })} />
```

After:

```tsx
const form = useFields(EMPTY);
<form onSubmit={form.onSubmit(change.submit)}>
  <TextField {...form.bind(name)} />
```

## Modularity and encapsulation: what holds

- One module talks to the server (`src/api/client.ts`); reading and writing go through `useApi` and
  `useSubmit`, so CSRF, submission keys, errors and the end of a session are handled once.
- Pages are built from the components of `src/components/`.
- What may be done is decided by the server and sent as flags (`can_decide`, `can_receive`,
  `can_correct`, `can_move`, `can_take_back`, `can_redistribute`); status names and colours come from
  `app/labels.py`. The front end has no business rule.

## Known compromises (not corrected, with the reason)

- **Search of the offers list by reference or donor** is a query in `api/offers.py`. It is new, and
  the brief forbids changing the services. It belongs in `OfferService.offers()`.
- **The API reads related objects** (`offer.lines`, `item.history()`) to serialize them. It writes
  nothing but through the services.
- **The API reuses helpers of the Django views** (`acceptance_details`, `record_redistribution`,
  `order_summary`, `property_rows`, `counts`). Five were private and were made public for this. It
  avoids a second copy of the same rule; a shared module would be cleaner than a dependency of one
  presentation layer on the other.
- **The four destinations and their fields are listed in the front end**
  (`NewRedistribution.tsx`), as in the Django page. What is required is checked by the server only.
  The list of search operators is repeated too.

## Step 20

| Smell or need | Correction |
| --- | --- |
| The menu list was inside the layout, and the command palette needs it too | `components/layout/modules.ts` |
| A reload button and a message separate on each correction form | one `SaveError` (dialog on 409, banner otherwise) |
| The API imported a model to list storage places | `storage_places()` in `app/forms.py`; found by the architecture test |
| The API rebuilt a search result from its private attributes | `SearchResults.narrowed(place=, status=)` |
| Two pages with their own inline drawing of a history or an empty list | `Timeline`, and `EmptyState` with a required next step |
