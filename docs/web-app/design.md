# Étape 1: UML design of the web application

The domain (models, services) is finished and unchanged. The new classes are those of a second presentation
layer: a JSON API (`Backend/app/api/`) and a React application (`Frontend/`). Both sit above the existing
services; neither holds a business rule.

## Choice: plain Django views, not Django REST Framework

- Validation already lives in `app/forms.py` and the services. DRF serializers would state it a second time,
  and the two could drift apart.
- Session authentication, CSRF and pagination are already in Django; the API needs no token, no browsable
  API and no content negotiation.
- No new dependency to pin and audit.
- Cost: the API has its own small error mapping and serializers (`app/api/http.py`, `serializers.py`).

## New classes of the API layer

![API classes](diagrams/api-classes.png) ([source](diagrams/api-classes.mmd))

| Module | Attributes | Methods (one per resource) | User stories |
| --- | --- | --- | --- |
| `ApiEndpoint` (decorator, `http.py`) | `methods`, `access` (public, member, admin) | authenticate, map an exception to the error shape, forbid caching | all |
| `ApiError` | `status`, `message`, `fields` | | all |
| `serializers.py` | | `status(value, kind)` → value, label, tone; one function per object | all |
| `SessionApi` | | csrf, login, logout, me, password, dashboard, lookups | US01, US02 |
| `OffersApi` | | offers, offer, decision, lines, line, receipt, document | US04 to US07, US10, US11 |
| `StockApi` | | stock, item, place, take_back, search, PDFs | US12 to US14, US19 to US21, US30 |
| `RedistributionsApi` | | redistributions, redistribution, record, shuttle_sheet | US15, US20 |
| `StatisticsApi` | | years, statistics, pdf | US22, US23 |
| `NotificationsApi` | | notifications, read, read_all | US08, US09 |
| `AdministrationApi` | | accounts, reference data, annual report, backups, restore | US03, US18, US24 to US27 |
| `ConfirmationApi` (public) | | confirmation, confirm, refuse, delivery, sale | US08, US09, US16, US17, US28 |

Errors have one shape: `{"error": "...", "fields": {"name": ["..."]}}`.

## Modules and components of the front end

![Front-end components](diagrams/frontend-components.png) ([source](diagrams/frontend-components.mmd))

| Module / component | Attributes (props, state) | Methods (behaviour) |
| --- | --- | --- |
| `api/client` | CSRF cookie | `get`, `post`, `put`, `del`; raises `ApiError(status, message, fields)`; reports a lost session |
| `useSubmit` | `busy`, `error`, submission `key` | send once, keep the field errors, toast on success |
| `Layout` | member, unread count, menu open | sidebar, drawer under 768 px, log out |
| `StatusBadge` | `status {value, label, tone}` | one colour per tone, always with its label |
| `Field` | `name`, `label`, `errors` | visible label, inline error tied by `aria-describedby` |
| `DataTable`, `Pagination` | columns, rows, page | sticky header, empty state, page links |
| `ConfirmDialog` | question, action | asked before refuse, deactivate, restore, delete |
| Pages | filters and page in the address | one per screen of the list below |

Pages: login, dashboard, offers (list, new, detail, edit), stock, item, search, redistributions (list, new,
detail), statistics, notifications, administration (accounts, reference data, annual report, backups),
password, public confirmation, 403, 404.

Addresses: the React application is under `/app/` and `/confirm/<token>`, because `/`, `/offers/` and the
others are the Django pages, which stay.

## Sequence diagrams

| Scenario | Diagram |
| --- | --- |
| Log in | ![login](diagrams/seq-login.png) ([source](diagrams/seq-login.mmd)) |
| Create and accept an offer | ![offer](diagrams/seq-offer.png) ([source](diagrams/seq-offer.mmd)) |
| A party confirms through the public link | ![confirm](diagrams/seq-confirm.png) ([source](diagrams/seq-confirm.mmd)) |
| Redistribute an item | ![redistribute](diagrams/seq-redistribute.png) ([source](diagrams/seq-redistribute.mmd)) |
| Search | ![search](diagrams/seq-search.png) ([source](diagrams/seq-search.mmd)) |

## As built (differences from this design)

The design was written before the code and is kept as it was. What changed while building:

| In the design | In the code |
| --- | --- |
| `api/client`: `get`, `post`, `put`, `del` | `api(path, {method, body, submissionKey})` and `download(path)` |
| `useMe` | `useApi<Me>("me/")`, no separate hook |
| `useSubmit`: `busy` | `useSubmit`: `pending`, `error`, `fields` |
| `Layout`, `RequireMember`, `RequireAdmin` | `AppLayout`, `Protected` and `AdminOnly` (in `App.tsx`) |
| `StatusBadge`, `Field` | `Badge`; `TextField`, `TextArea`, `Select`, `Checkbox`, `CheckboxGroup` |
| | Added: `useFields`, `QueryView`, `DownloadLink`, `BarChart`, `ItemTable`, `ConfirmationTable` |
