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

## Step 20: public home page and interactivity

The domain is unchanged; everything is in the two presentation layers.

### Addresses

| Address | Page | Who |
| --- | --- | --- |
| `/app/` | home page of the association | everyone |
| `/app/login` | log in | everyone |
| `/app/dashboard` and the other pages under `/app/` | the application (dashboard moved from `/app/`) | members |
| `/confirm/<token>` | answer to a personal link | the party |

`/` is still the Django home page.

### New in the API (all read only; members only, except `public/figures/`)

| Endpoint or parameter | Gives |
| --- | --- |
| `public/figures/` (**public**) | offers received and items redistributed this year: two numbers, cached on the server for 10 minutes |
| `statistics/monthly/?year=` | offers received and items gone, month by month |
| `statistics/details/?year=&section=&row=` | the list behind one bar, 50 a page |
| `search/?place=&status=` | two more filters |
| `redistributions/?status=` | only those of one status |
| `lookups/` | also `storage_places`, `item_statuses` |
| `items/<ref>/` history | also `kind` and the `confirmation` of an entry |
| header `X-Background: 1` on a GET | the session is read and not renewed |

The queries behind the bars are in `app/statistics_lists.py`: the API may not import the models.

The public figures are the same as those of the dashboard (offers received; departures of the year).
They hold nothing about a person. The cache is per server process, so a new figure may take up to
10 minutes to appear.

One service changed: `SearchResults.narrowed(place=, status=)` limits a search to one storage place
and one status.

### New modules of the front end

| Module | Role |
| --- | --- |
| `pages/home/` | home page; the figures of the year and the contact section show only when they have something |
| `config/site.ts` | contact details, empty until the real ones are known |
| `api/usePoll` | reads again every 30 s, not while the tab is hidden |
| `api/useMarkRead` | optimistic "mark as read", undone on refusal |
| `components/layout/CommandPalette` | Ctrl+K / Cmd+K and "?" |
| `components/ui/Timeline`, `MonthlyChart`, `ResultMark`, `EmptyBox` | drawings in SVG |
| `components/ui/SaveError`, `UnsavedDialog`, `OfflineBanner` | conflict, unsaved form, server unreachable |
| `lib/useReveal`, `useCountUp`, `useDebounced`, `useAnswerToasts`, `useLiveErrors`, `rules` | behaviour |

### A live update

```mermaid
sequenceDiagram
    actor Donor
    participant Page as Offer page (member)
    participant API
    Donor->>API: POST confirmations/<token>/confirm/
    loop every 30 s, tab visible
        Page->>API: GET offers/<ref>/ (X-Background: 1)
        API-->>Page: the offer, session not renewed
    end
    Page->>Page: badge lights up, "The donor confirmed"
```

The router is now a data router (`createBrowserRouter`), which is what allows asking before an
unsaved form is left.
