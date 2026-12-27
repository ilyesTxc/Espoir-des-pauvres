# L'espoir des Pauvres

Web application to manage the donations of a Tunisian charity: offers received from donors, stock, redistribution to people in need, and yearly statistics. Course project for Genie Logiciel.

## Context

The association tracks every donated item on paper. This causes three problems: it cannot quickly tell whether an item is in stock, it cannot trace what happened to an item, and it has no yearly statistics. The application replaces the paper sheets with a central, reliable and fast web application.

## Actors

- **Association member (primary actor):** logs in and operates the application.
- **Secondary actors:** donor, carrier, beneficiary, dépôt-vente (consignment shop) and buyer at the bi-annual sale. They have no account. They confirm their part of an order through a personal link.

## Modules

| Module | Purpose |
| --- | --- |
| Offers | Record offers (1 to n lines), accept or refuse them, request confirmations |
| Stock | View stock by place, change place, redistribute, take back from a dépôt-vente |
| Search | Find items by category, keywords or properties |
| Statistics | Yearly figures, printable as PDF |
| Administration | Login, accounts, backup, restore, annual report, settings |

## Main rule: double verification

An order (an accepted offer or a redistribution) is confirmed only when the association member and the secondary actor concerned have both confirmed it. Links are valid for 7 days. After that the order expires: it disappears from the lists but stays in the database for statistics and traceability.

```mermaid
stateDiagram-v2
    [*] --> InProgress: member records the offer
    InProgress --> AwaitingConfirmation: member accepts and links are sent
    InProgress --> Refused: member refuses
    AwaitingConfirmation --> Confirmed: all parties confirm
    AwaitingConfirmation --> InProgress: a party refuses
    AwaitingConfirmation --> Expired: 7 days without confirmation
    Confirmed --> Received: carrier confirms delivery
    Received --> [*]: items created in stock
    Refused --> [*]
    Expired --> [*]
```

Items are created in the stock only when the carrier confirms delivery to the storage place: one item per unit, each with a unique reference.

## Architecture

Three layers, plus two external services.

```mermaid
flowchart TD
    A[Browser: web application, React] --> J2[JSON API: app/api]
    B[Browser: HTML pages, confirmation page] --> V[Presentation layer]
    J2 --> S
    V --> S[Business layer: services]
    S --> D[Data layer: classes mapped to tables by the ORM]
    D --> DB[(PostgreSQL or MySQL)]
    S --> N[SMS or email gateway]
    J[Scheduler: daily expiry, nightly backup] --> S
```

## Domain model

Overview of the main classes. Attributes and methods are in the specification page.

```mermaid
classDiagram
    Order <|-- Offer
    Order <|-- Redistribution
    Redistribution <|-- GardeMeubleDeparture
    Redistribution <|-- BiannualSale
    Redistribution <|-- ConsignmentDeposit
    Redistribution <|-- DirectGift
    Order "1" *-- "1..*" Confirmation
    Offer "1" *-- "1..*" OfferLine
    OfferLine "1" --> "0..*" Item : creates at delivery
    Redistribution "0..*" --> "1" Item
    Item "1" *-- "0..*" HistoryEvent
    Item "0..*" --> "1" StorageLocation
    Member "1" --> "0..*" Order : verifies
```

## Project structure

```
Backend/
  app/models/     Order, Offer, OfferLine, Confirmation, Item, Redistribution, ...
  app/services/   auth, offer, confirmation, stock, redistribution,
                  search, statistics, backup
  app/views/      the Django pages
  app/api/        the JSON API of the web application
  tests/          unit, web and API tests, the Gherkin scenarios
Frontend/         the web application (React, TypeScript), its tests in src/ and e2e/
docs/             specification, AI usage notes, web-app/ (design, review, validation)
```

## Technology

Python with Django, MySQL (SQLite for tests and the demo), a JSON API, React with TypeScript and Tailwind in the browser (Django template pages are kept beside it), HTTPS for all communication.

## Getting started

```
git clone <repository-url>
cd <repository-folder>/Backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
pytest -m perf --no-cov   # the real-time tests, not in the default run
ruff check . && ruff format --check .
```

`python manage.py ...` reads its settings from `Backend/.env`: copy `.env.example` to `.env` and set
`DEBUG=1` on a development machine. In production set `DEBUG=0`, a long random `SECRET_KEY` and
`ALLOWED_HOSTS` (see `.env.example`). `pytest` needs no `.env`.

### The web application

One command shows the whole application with demo data, on a throw-away SQLite database
(development only; needs Python, Node 22 and npm):

```
cd Backend
./run_demo.sh --reset        # builds Frontend/, creates the demo data, serves everything
```

Then open `http://localhost:8000/app/` (web application) or `http://localhost:8000` (Django
pages). The demo accounts are `admin` (administrator) and `member`; their password is the value
of `DEMO_PASSWORD`, `demo-password-1` when it is not set (`seed_demo` prints it).

`/app/` is the public home page of the association; members log in from it and reach the dashboard at
`/app/dashboard`. In the application, `Ctrl+K` (`Cmd+K`) goes to a page or a reference and `?` lists
the shortcuts. Open pages read again every 30 s without keeping the session alive. The home
page shows the offers received and items redistributed this year, and a contact section once the
details are filled in `Frontend/src/config/site.ts`.

**Development**, with automatic reload, in two terminals:

```
cd Backend  && DEBUG=1 python manage.py runserver 8000
cd Frontend && npm install && npm run dev      # http://localhost:5173/app/
```

The Vite server passes `/api` to Django, so the browser sees one origin and the session and CSRF
cookies work as in production.

**Production**: build the application, then let Django and the web server serve it.

```
cd Frontend && npm ci && npm run build
cd ../Backend && python manage.py collectstatic --noinput
```

Django answers `/app/...` and `/confirm/<token>` with the built `index.html`; the web server
serves `/static/` from `Backend/staticfiles` (the application's files are in `static/spa/`).
The confirmation links open the page of the web application: set
`CONFIRMATION_LINK_BASE_URL=https://<your host>/confirm/` in production. The Django page
(`/confirmations/<token>`) still works, for links already sent.

**Tests of the web application**, in `Frontend/`:

```
npm run lint
npm test                              # components and pages, the API mocked
npx playwright install chromium       # once
npm run e2e                           # the Gherkin scenarios in a browser, on the demo data
```

### Production variables

Set these in the environment (or in `Backend/.env`; the environment wins):

```
DEBUG=0
SECRET_KEY=<at least 50 random characters>
ALLOWED_HOSTS=espoir.example.tn,www.espoir.example.tn
```

Then check the settings: `python manage.py check --deploy` reports no issue. `SECURE_HSTS_SECONDS`
is optional (default one year). To run the site, also set the database (`DB_ENGINE`, `DB_NAME`,
`DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`), the email (`EMAIL_HOST`, ...) and
`CONFIRMATION_LINK_BASE_URL` variables: see `.env.example`.

### Scheduled jobs (cron)

Two jobs run on the server, from the `Backend` folder with its virtual environment:

| Job | When | What it does |
| --- | --- | --- |
| `python manage.py expire_orders` | every day | Expires the offers and redistributions still waiting for answers 7 days after their links were sent (a reserved item is back in stock). |
| `python manage.py backup_database` | every night | Writes a checked backup of the database in `BACKUP_DIR` (default `Backend/backups`). On failure it tries once more, then emails the members and exits with an error. |

`crontab -e` on the server (replace `/srv/espoir` with the folder of the project):

```
# Every day at 00:15: expire the orders not confirmed within 7 days
15 0 * * * cd /srv/espoir/Backend && .venv/bin/python manage.py expire_orders >> logs/expire_orders.log 2>&1
# Every night at 02:30: back up the database
30 2 * * * cd /srv/espoir/Backend && .venv/bin/python manage.py backup_database >> logs/backup_database.log 2>&1
```

Create the `logs` folder once (`mkdir -p /srv/espoir/Backend/logs`). Cron uses the server's time zone.
Backups can also be made, downloaded and restored by an administrator from the Administration page.

## Work plan

| Step | Content | Status |
| --- | --- | --- |
| 1 | UML design from the user stories | Done |
| 2 | Generate the Python classes with AI  | Done |
| 3 | Refactoring: code smells, modularity, encapsulation | Done |
| 4 | Code review: functional, validation, robustness, security | Done  |
| 5 | Validation against the Gherkin scenarios | Done  |

Sprints: 1 = access and offers, 2 = double verification, stock, history and search, 3 = redistribution and documents, 4 = statistics and data management.

## Documentation

The full specification, user stories, Gherkin scenarios and diagrams are in the Notion page "Specifications Sheet in a nutshell".
