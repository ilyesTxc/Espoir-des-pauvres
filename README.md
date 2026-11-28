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
    B[Browser: HTML pages, confirmation page] --> V[Presentation layer]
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
app/
  models/      Order, Offer, OfferLine, Confirmation, Item, Redistribution, ...
  services/    auth, offer, confirmation, stock, redistribution,
               search, statistics, backup
tests/         unit tests taken from the Gherkin scenarios
docs/          specification, diagrams, AI usage notes
```

## Technology

Python with Django or Flask (to be decided), PostgreSQL or MySQL, HTML and CSS in the browser, HTTPS for all communication.

## Getting started

```
git clone <repository-url>
cd <repository-folder>/Backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest
ruff check . && ruff format --check .
```

## Work plan

| Step | Content | Status |
| --- | --- | --- |
| 1 | UML design from the user stories | Done |
| 2 | Generate the Python classes with AI | To do |
| 3 | Refactoring: code smells, modularity, encapsulation | To do |
| 4 | Code review: functional, validation, robustness, security | To do |
| 5 | Validation against the Gherkin scenarios | To do |

Sprints: 1 = access and offers, 2 = double verification, stock, history and search, 3 = redistribution and documents, 4 = statistics and data management.

## Documentation

The full specification, user stories, Gherkin scenarios and diagrams are in the Notion page "Specifications Sheet in a nutshell".
