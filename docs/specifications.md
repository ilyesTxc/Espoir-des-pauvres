# Specifications Sheet in a nutshell

# PART 1 : Requirements Analysis

### **The Company and Its Role**

**“L’espoir des Pauvres”** is a Tunisian charity, currently headed by M. Génie Logiciel.

- **Mission:** to help people in difficulty.
- **What it does:** it provides furniture and other material necessities to people who request them.
- **How it gets its goods:** it frequently receives offers of donated household items (furniture, cutlery, appliances, etc.). It reviews each offer and decides whether to accept it; accepted items are stored and later given to those in need.

### The Problem

The association currently manages donation offers and stock using **paper tracking sheets** (one per item). This leads to three main shortcomings:

1. **Lack of responsiveness:** when someone phones in with a need, the association cannot quickly confirm whether the requested item is in stock.
2. **Weak traceability:** it cannot always say what happened to a donated item (its path and the timing of each step).
3. **No yearly statistics:** at the end of the year, it does not know exactly how many donation offers it received or how many it accepted.

### The Objective

#### 1. Reliability (the first stated objective)

The application must be **extremely reliable**. It handles the core activity of the association and will be used daily and intensively, so there should be no weak points. The server must be highly available and the data automatically backed up.

#### 2. Main objectives (details)

- **Immediate stock status:** produce an up-to-date view of the stock at any moment.
- **Traceability:** see where an item is in its life cycle within the association (received, stored, redistributed, etc.).

#### 3. Daily management of donation offers

- **Referencing (*référencement*):** record each offer with its status (accepted or refused), date, donor name, and other details.
- **Shuttle sheets (*fiches navettes*):** print transport sheets for two operations:
    - **reception** of a donated item (picking it up from the donor)
    - **redistribution** (delivering it to a person in need)

#### 4. Fast response

The application must respond quickly to the user's needs (under 2 seconds for a search), even over the network.

#### 5. Second-level objectives

These follow from the main ones:

- **Statistics** based on the recorded information (this covers the yearly count of offers received vs. accepted mentioned in the introduction).
- **Printing** of certain pages, such as donation sheets and referencing sheets.

### **Constraints:**

- It is a **web application**: it is accessed through a web browser, and all data is stored in a central database on a server.
- It must be usable through a standard web browser by anyone with basic office-computer skills.
- The interface must be easy to understand and follow the same process as the current paper tracking sheets.

| <u>**Functional Requirements**</u> | <u>**Non-Functional Requirements**</u>  |
| --- | --- |
| **FR01:** Fast access to the **sorted list** and descriptions of the objects in stock. | Consistent, responsive, high-quality web UI because of the intensive daily use, plus an online help page |
| **FR02:** After an object enters the stock, generate an **A4 page** summarizing its characteristics and clearly showing its reference. | Client: any recent web browser (Chrome, Firefox, Edge). Server: hosting with a web server and a DBMS |
| **FR03:** Assign a u**nique reference** to each object, to distinguish nearly identical objects. | Network: internet or local network (intranet) required; all communications over HTTPS |
| **FR04:** Produce statistics from the recorded data: **accepted offers per year and per category**, **donors per year**, **donations per year**. | Back end in **Python** with a web framework (**Django** or **Flask**); HTML/CSS pages in the browser; OS-independent; database such as MySQL or PostgreSQL |
| **FR05:** Print standard documents: **donation tracking sheets** (fiches de suivi de don), **stock sheets** (fiches de stock), and **statistics**. | Reliability: "extremely reliable", since it is the core of the association's activity; database transactions guarantee unique references; automatic backups |
| **FR06:** **Back up and archive** the data (for example, by printing an **annual report**). | Usable by anyone with basic office software skills  |
| **FR07:** Record every donation offer with its characteristics: donor name, date, and whether it was accepted or refused (referencing). | Quick response to user needs and searches (under 2 seconds) |
| **FR08:** Track each accepted donation’s full history (traceability). | Security: user authentication, hashed passwords, role-based access control, session management, protection against OWASP Top 10 attacks (SQL injection, XSS, CSRF) |
| **FR09:**Authenticate association members and manage user accounts. | Concurrency: several members can use the application at the same time without data conflicts |
| **FR10:** Print the **shuttle sheets** (fiches navettes) for reception and redistribution. | Availability: the server must be accessible during the association's working hours |
| **FR11:** Export printable documents as A4 PDF files. | Traceability: every action and every confirmation is logged with the user, the date and the time, and cannot be deleted |
| **FR12:** **Double verification of orders**: an order (acceptance of an offer, or redistribution of an item) is accepted only after it has been verified **both** by the association member and by the secondary actor concerned (donor, carrier, beneficiary, dépôt-vente or buyer at the bi-annual sale). It becomes a **confirmed order** only when both parties have confirmed it. | Confirmation links are personal, single-use and expire after a set delay |
| **FR13:** Send each secondary actor concerned a secure link (SMS or email) to confirm or refuse their part of an order, and show the member the confirmation status of every order. | Personal data protection: donor and beneficiary details are visible only to logged-in members and kept for a limited period |

## <u>**Functionalities of the application:**</u>

### Module 1: Offer management (*Gestion des offres*) — spec 4.1

**Purpose:** record every donation proposed to the association and decide what to do with it.

| ID | Functionality | Description |
| --- | --- | --- |
| F1.1 | Record an offer | Enter a new offer with: reception date, donor name, phone, address, and **one or more offer lines**. Each line gives a category, the nature and the quantity (e.g. “1 colour TV”, “4 kitchen chairs”) and a description. No reference is entered here: references are generated when the items enter the stock (F1.4). |
| F1.2 | Decide on an offer | Set the **acceptance** field to *Oui*, *Non*, or *En cours de traitement*. New offers can start as “in progress”. When the member chooses *Oui*, the offer goes to *En attente de confirmation* until the donor and the carriers confirm it (F1.7). |
| F1.3 | Record acceptance details | If accepted, enter: acceptance date, transport date, carriers, vehicles, planned storage place (Garde-meuble or Dépôt-vente). The accepting member is filled in automatically with the logged-in user. |
| F1.4 | Validate the offer | Once accepted, complete **and confirmed by the donor and the carriers** (F1.7), the offer becomes a **confirmed order**. The items are **created in the stock only when the carrier confirms their delivery to the storage place**: one item per unit (an offer of 4 chairs gives 4 items), each with a unique reference generated by the server. An item that has not arrived can therefore never be promised on the phone. |
| F1.5 | Consult and edit offers | List all offers (accepted, refused, in progress), open one, and correct it. Refused offers are kept, because the statistics need them. |
| F1.6 | Print offer documents | Generate as A4 PDF (to print or download) the donation tracking sheet (fiche de suivi de don), the referencing sheet, and the reception shuttle sheet (fiche navette). |
| F1.7 | Confirm the offer (double verification) | The donor and each carrier receive a secure link to confirm (or refuse) the accepted offer and the pickup date. The member sees the status of each confirmation. If a party refuses, the offer goes back to “En cours de traitement”. The links are valid for **7 days**: if any party has not confirmed after 7 days, the offer **expires**. It disappears from the lists of offers to process, but it is kept in the database for the statistics and the traceability. Every confirmation is recorded in the history. |

### Module 2: Stock management (*Gestion des stocks*) — spec 4.2

**Purpose:** know what is in stock and where, and record items leaving.

| ID | Functionality | Description |
| --- | --- | --- |
| F2.1 | View stock by warehouse | Show stored items grouped by storage place (garde-meuble, dépôt-vente), as a sorted list with descriptions. |
| F2.2 | Print the A4 item sheet | When an item enters stock, generate a one-page A4 PDF summary of its characteristics with its reference clearly shown. |
| F2.3 | Change storage place | In the page **“Saisie d’un don”**, change the field *current storage place* (e.g. an item at a dépôt-vente is taken back because an elderly person asked for it). This is not a final departure; the move and its date are recorded in the item history. |
| F2.4 | Redistribute a donation | In the menu **“Redistribution d’un don**,” record that an item **permanently leaves** the association. The user picks one of four destinations (F2.5 to F2.8). The departure becomes final only after the receiving party has confirmed it (F2.12). |
| F2.5 | Destination: Garde-meuble | Record the deposit date at the garde-meuble and the person who collects the item. |
| F2.6 | Destination: bi-annual sale | Record the accounting data (estimated amount and amount obtained at the sale) and the buyer’s name and phone. The buyer confirms the purchase and the amount paid through a secure link (F2.12). |
| F2.7 | Destination: dépôt-vente | Record: deposit date, estimated amount, sale date, and the amount the dépôt-vente paid back to the association. The deposit counts as a **departure** (statistics), but until the item is sold it stays visible in the search as “at the dépôt-vente” and can be **taken back** (F2.13). The departure becomes final when the dépôt-vente confirms the sale. |
| F2.8 | Destination: direct gift | Record the general data (reference, description, type, request date, acceptance date, accepting member), the transport data (date, carriers, vehicles), and the receiver (requester name — organization or individual —, beneficiary name, phone, address). |
| F2.9 | Manage several dépôt-ventes | A dropdown lets the user choose which dépôt-vente receives the item. Only one partner exists today, but the design must allow more. |
| F2.10 | Item history (traceability) | For each item, show its full path: offer, acceptance, storage, moves, final departure, with dates. |
| F2.11 | Print stock documents | Generate as A4 PDF the stock sheet (fiche de stock) and the redistribution shuttle sheet. |
| F2.12 | Confirm the redistribution (double verification) | The receiving party (beneficiary, dépôt-vente, buyer at the bi-annual sale, carriers) receives a secure link to confirm the delivery or the deposit; the dépôt-vente also confirms the sale and the amount paid back. Until then the item is shown as “reserved” and stays in the stock. If the party has not confirmed after **7 days**, the redistribution expires and the item becomes available again. |
| F2.13 | Take back an item from a dépôt-vente | If a person asks for an item that is at a dépôt-vente and not yet sold, the member takes it back: the item returns to the stock (garde-meuble) and the move is recorded in its history (spec 4.2.4, remark). |

### Module 3: Search (*Rechercher*) — spec 4.4

**Purpose:** answer quickly when someone phones in with a need.

| ID | Functionality | Description |  |
| --- | --- | --- | --- |
| F3.1 | Search by category | Find all items of a category (tables, beds, fridges...). |  |
| F3.2 | Search by keywords | Find items by words in their description. |  |
| F3.3 | Search by properties | Filter on item properties, e.g. “all tables wider than 1 m”. |  |
| F3.4 | Show results | List matching items located in **warehouses or dépôt-ventes**, with their location and reference. Items at a dépôt-vente are marked “can be taken back”; reserved items are marked as such. |  |

### Module 4: Statistics (*Statistiques*) — spec 4.3

**Purpose:** give the association yearly figures on the donations that passed through it.

| ID | Statistic |
| --- | --- |
| F4.1 | Number of offers received |
| F4.2 | Number of donors and of beneficiaries |
| F4.3 | Number of offers accepted, and the received/accepted ratio **per item category** |
| F4.4 | Sales **volume** by destination (the four destinations) |
| F4.5 | Sales **value** by destination |
| F4.6 | Main categories of items in stock |
| F4.7 | Stock evolution over time |
| F4.8 | Print or export all or part of the statistics as PDF with one click on a **Print / Export button** |

### Module 5: Administration: access, settings and data

**Purpose:** control access, protect the data and configure the application.

| ID | Functionality | Description |  |
| --- | --- | --- | --- |
| F5.1 | Back up data | Automatic scheduled backup of the database on the server, plus a manual export a member can download |  |
| F5.2 | Restore data | Reload a previous backup. |  |
| F5.3 | Archive and annual report | Archive the year’s data and print an annual report (*bilan annuel*). |  |
| F5.4 | Application settings | Manage parameters such as the list of dépôt-ventes, item categories, and association members. |  |
| F5.5 | Log out | End the session safely (the session also expires automatically after a period of inactivity). |  |
| F5.6 | Log in  | The member enters a username and password to access the application. |  |
| F5.7 | Manage accounts  | A member creates, edits or disables member accounts. |  |

### Cross-cutting rules :

- Each item has a u**nique reference**, to tell apart nearly identical objects.
- The application is a **web application**; all data is stored centrally on the server and accessed through a browser
- It must be **very reliable**, **fast** and **secure**, and usable by anyone with basic office skills.
- The interface should **mirror the current paper tracking sheets**.
- Every action requires the member to be logged in; the session expires automatically after a period of inactivity.
- **Double verification:** no order is accepted on one side only. The member verifies it for the association, and the secondary actor concerned confirms it through a secure link. Both confirmations are stored in the item history, which gives full transparency and traceability.

## Illustrations for the app internal functionality :

![image.png](Specifications%20Sheet%20in%20a%20nutshell/image.png)

![image.png](Specifications%20Sheet%20in%20a%20nutshell/image%201.png)

![image.png](Specifications%20Sheet%20in%20a%20nutshell/image%202.png)

## **Actors and their roles:**

### Primary actor (uses the application)

| Actor | Type | Role | Modules used |
| --- | --- | --- | --- |
| **Association member** (user) | Primary | Logs in before any action. Operates the application through a web browser. Records offers, decides on them (accept, refuse, in progress), manages stock, redistributes items, searches the stock when someone phones in, prints sheets and statistics, makes backups, and manages settings and user accounts. Verifies every order on the association side; the order is accepted only when the secondary actor concerned has also confirmed it. | All five: offers, stock, search, statistics, administration |

### Secondary actors (confirm their part of an order)

They do not log in to the application and have no account. They receive a personal, single-use link (SMS or email) that opens a simple confirmation page where they confirm or refuse their part of an order.

| Party | Type | Role in the process | Link with the application (data recorded + confirmation) |
| --- | --- | --- | --- |
| **Donor** | Secondary | Proposes a donation offer to the association. | Their name, phone and address are recorded in the offer. Confirms the accepted offer and the pickup date before the item enters the stock. |
| **Beneficiary / requester** | Secondary | A person in need (or an organization) who asks for an item and receives it. | Their details are recorded at redistribution (direct gift). The search module serves their request. Confirms receipt of the item; the gift is final only after this confirmation. |
| **Dépôt-vente (consignment partner)** | Secondary | Receives items to sell and pays the association back. | Selected from a dropdown. Deposit date, sale date and amount paid back are recorded. Confirms the deposit, then the sale and the amount paid back. |
| **Carriers** | Secondary | Transport items at reception and at redistribution. | Their names and vehicles are recorded on the offer and on the shuttle sheet. Confirm each pickup and each delivery. |
| **Buyer** (bi-annual sale) | Secondary | Buys an item at the bi-annual sale. | Name, phone and amount paid are recorded. Confirms the purchase and the amount paid. |

## Ambiguities and questions for the client

| # | Missing or unclear information | Question to ask the client |
| --- | --- | --- |
| Q1 | Double verification: secondary actors are external, and the spec only records a phone number for them. | How should donors, beneficiaries, carriers, dépôt-ventes and buyers confirm: link by SMS, link by email, or signature on the shuttle sheet? What if a person has no phone or email? |
| Q2 | No rule for a confirmation that never comes. | How long can an order wait for a confirmation? What happens when the link expires or the party refuses? |
| Q3 | The garde-meuble is a storage place (4.1) and also a redistribution destination (4.2), while redistribution means a final departure. | Is the garde-meuble an internal warehouse, or a place where the item is handed over to a person who collects it? |
| Q4 | Item reference: 4.1 lists it among the offer fields, while FR03 requires a unique reference per object. | Who assigns the reference, and when? (Our proposal: the server generates it when the item enters the stock.) |
| Q5 | An offer has a quantity (e.g. “4 chairs”). | One reference per unit or one per lot? |
| Q6 | Search by properties (“tables wider than 1 m”), but no dimension field exists in the offer. | Which properties must be recorded for each category (dimensions, colour, condition…)? |
| Q7 | Statistics ask for sales volume and value for the four destinations, but direct gifts and the garde-meuble have no sale. | For these destinations, should we show only the number of items, or an estimated value? |
| Q8 | The “Fichier” module (4.5) and “Évolution de l’application” (5) are in the table of contents but not written. | What should these sections contain? |
| Q9 | One role only: every member can restore the database or disable accounts. | Should restore and account management be reserved to the president or a manager? |
| Q10 | Phone numbers and addresses of donors and beneficiaries are stored. | How long must they be kept, and must people give their consent? |
| Q11 | Carriers and vehicles are free text in the spec. | Are carriers volunteers or companies? Should carriers and vehicles be managed as lists? |

### Decisions taken by the team (until the client answers)

- **Orders (Q1):** an offer or a redistribution becomes a **confirmed order** only when the member and the secondary actor concerned have both confirmed it.
- **7-day expiry (Q2):** confirmation links are valid for 7 days. If a party has not confirmed in time, the order expires: it disappears from the lists to process but stays in the database for the statistics and the traceability.
- **Garde-meuble (Q3):** it is a storage place (the item stays in the stock). The “Garde-meuble” destination of the spec means handing the item over to the person who collects it.
- **Dépôt-vente:** a deposit is a departure, but the item can still be taken back until the dépôt-vente confirms the sale.
- **Reference (Q4):** generated by the server when the item enters the stock.
- **Quantity (Q5):** an offer has 1 to n lines; each unit becomes its own item with its own reference.
- **Entry into the stock:** items are created only when the carrier confirms their delivery to the storage place.
- **Bi-annual sale:** the buyer confirms the purchase.

## User Stories and Product Backlog

Priority: **Must** / **Should** / **Could** (MoSCoW). Points: relative effort (Fibonacci). The backlog is ordered by priority and sprint.

| ID | User story | Source | Priority | Points | Sprint |
| --- | --- | --- | --- | --- | --- |
| US01 | As a **member**, I want to log in with my username and password, so that only authorised members can access the data. | FR09, F5.6 | Must | 2 | 1 |
| US02 | As a **member**, I want to log out, and my session to expire after inactivity, so that nobody can use my session. | F5.5 | Must | 1 | 1 |
| US03 | As a **member**, I want to create, edit and disable member accounts, so that only current members have access. | FR09, F5.7 | Must | 3 | 1 |
| US04 | As a **member**, I want to record a donation offer with the donor’s details, so that no offer is lost. | FR07, F1.1 | Must | 3 | 1 |
| US05 | As a **member**, I want to list, open and correct offers, so that the records stay accurate. | F1.5 | Must | 2 | 1 |
| US06 | As a **member**, I want to set an offer to Oui, Non or En cours de traitement, so that every offer has a clear decision. | F1.2 | Must | 2 | 1 |
| US07 | As a **member**, I want to enter the acceptance details (dates, carriers, vehicles, planned storage place), so that the pickup can be organised. | F1.3 | Must | 3 | 1 |
| US08 | As a **donor**, I want to confirm the accepted offer and the pickup date through a link, so that the agreement is verified by both sides. | FR12, FR13, F1.7 | Must | 5 | 2 |
| US09 | As a **carrier**, I want to confirm each pickup and delivery through a link, so that every transport is traced. | FR12, F1.7, F2.12 | Should | 3 | 2 |
| US10 | As a **member**, I want each delivered item to be created in the stock with its own unique reference, so that nearly identical items are not mixed up and nothing is promised before it arrives. | FR03, F1.4 | Must | 3 | 2 |
| US11 | As a **member**, I want to print the tracking sheet, the referencing sheet and the reception shuttle sheet as A4 PDF, so that the carriers have a paper copy. | FR05, FR10, FR11, F1.6 | Should | 3 | 3 |
| US12 | As a **member**, I want to see the stock grouped by storage place as a sorted list, so that I know immediately what we have. | FR01, F2.1 | Must | 3 | 2 |
| US13 | As a **member**, I want to print an A4 sheet for each item entering the stock, so that its reference is clearly shown on it. | FR02, F2.2 | Should | 2 | 3 |
| US14 | As a **member**, I want to change an item’s current storage place, so that its location stays correct when it moves. | F2.3 | Should | 2 | 2 |
| US15 | As a **member**, I want to redistribute an item to one of the four destinations with the matching data, so that its final departure is recorded. | F2.4 – F2.8 | Must | 5 | 3 |
| US16 | As a **beneficiary**, I want to confirm that I received the item through a link, so that the gift is verified by both sides. | FR12, F2.12 | Must | 3 | 3 |
| US17 | As a **dépôt-vente**, I want to confirm the deposit, then the sale and the amount paid back, so that the accounts are verified by both sides. | FR12, F2.7, F2.12 | Should | 3 | 3 |
| US28 | As a **buyer at the bi-annual sale**, I want to confirm my purchase and the amount I paid through a link, so that the sale is verified by both sides. | FR12, F2.6, F2.12 | Should | 2 | 3 |
| US29 | As a **member**, I want an order that is not confirmed by all parties within 7 days to expire, so that the lists only show orders that are still alive. | FR12, F1.7, F2.12 | Must | 2 | 2 |
| US30 | As a **member**, I want to take back an unsold item from a dépôt-vente, so that I can give it to a person who needs it. | F2.13 | Should | 2 | 3 |
| US18 | As a **member**, I want to choose the dépôt-vente from a list I can extend, so that we can work with several partners. | F2.9, F5.4 | Could | 2 | 3 |
| US19 | As a **member**, I want to see the full history of an item with dates and confirmations, so that I can say exactly what happened to it. | FR08, F2.10 | Must | 3 | 2 |
| US20 | As a **member**, I want to print the stock sheet and the redistribution shuttle sheet, so that deliveries have a paper copy. | FR05, FR10, F2.11 | Should | 2 | 3 |
| US21 | As a **member**, I want to search the stock by category, keywords or properties, so that I can answer a phone request in a few seconds. | F3.1 – F3.4 | Must | 5 | 2 |
| US22 | As a **member**, I want to see the statistics of a chosen year, so that we know how many offers we received and accepted. | FR04, F4.1 – F4.7 | Should | 5 | 4 |
| US23 | As a **member**, I want to print or export all or part of the statistics as PDF in one click, so that I can share them. | FR05, F4.8 | Could | 2 | 4 |
| US24 | As a **member**, I want the database to be backed up automatically and to download a manual backup, so that no data is lost. | FR06, F5.1 | Must | 3 | 4 |
| US25 | As a **member**, I want to restore a previous backup, so that we can recover after a problem. | F5.2 | Should | 3 | 4 |
| US26 | As a **member**, I want to archive the year and print the annual report, so that we keep a yearly record. | FR06, F5.3 | Could | 3 | 4 |
| US27 | As a **member**, I want to manage item categories and other settings, so that the classification can evolve. | F5.4 | Should | 2 | 4 |

**Sprints:** 1 = access and offers · 2 = double verification, stock, history, search · 3 = redistribution and documents · 4 = statistics and data management.

## Acceptance criteria (Gherkin)

```gherkin
Feature: Log in (US01, US02)

  Scenario: Successful login
    Given an active member account "sami"
    When the member enters "sami" and the correct password
    Then the main menu is displayed
    And the login is recorded with its date and time

  Scenario: Wrong password
    Given an active member account "sami"
    When the member enters "sami" and a wrong password
    Then the message "Invalid username or password" is shown
    And no session is opened

  Scenario: Session expired
    Given a logged-in member inactive for longer than the session timeout
    When the member opens any page
    Then the login page is displayed
```

```gherkin
Feature: Double verification of an accepted offer (US06, US07, US08, US10)

  Background:
    Given a logged-in member
    And an offer "O-2026-015" with status "En cours de traitement"

  Scenario: The member accepts, the donor has not confirmed yet
    When the member sets acceptance to "Oui" and enters complete acceptance details
    Then the offer status becomes "En attente de confirmation"
    And a confirmation link is sent to the donor and to each carrier
    And the item is not in the stock yet

  Scenario: All parties confirm, then the items are delivered
    Given the offer "O-2026-015" with one line "4 kitchen chairs" is "En attente de confirmation"
    When the donor and every carrier confirm through their links
    Then the offer becomes a confirmed order
    And no item is in the stock yet
    When the carrier confirms the delivery to the garde-meuble
    Then 4 items are created in the stock, each with its own unique reference
    And each confirmation is recorded in the history with its date and time

  Scenario: The donor refuses
    Given the offer "O-2026-015" is "En attente de confirmation"
    When the donor refuses through the link
    Then the offer goes back to "En cours de traitement"
    And the member sees that the donor refused

  Scenario: Nobody confirms within 7 days
    Given the offer "O-2026-015" has been "En attente de confirmation" for 7 days
    And the donor has not confirmed
    When the daily check runs
    Then the offer status becomes "Expired"
    And the offer no longer appears in the list of offers to process
    And it is still counted in the statistics

  Scenario: Expired link
    Given a confirmation link sent more than 7 days ago
    When the donor opens the link
    Then the message "This link has expired" is shown
    And no confirmation is recorded

  Scenario: Incomplete acceptance details
    When the member sets acceptance to "Oui" without any carrier
    Then the missing fields are highlighted
    And the offer stays "En cours de traitement"
```

```gherkin
Feature: Redistribute an item (US15, US16)

  # Corrected on 2026-11-29 (team decision): carriers also confirm a direct gift, as in F2.12 and US09.
  Scenario: Direct gift confirmed by the beneficiary and the carrier
    Given the item "REF-0042" is in stock
    When the member records a direct gift with requester, beneficiary and transport data
    Then the item is shown as "awaiting confirmation"
    And a confirmation link is sent to the beneficiary and to each carrier
    When the beneficiary confirms receipt through the link
    Then the redistribution stays "awaiting confirmation"
    And the item is still reserved in the stock
    When the carrier confirms the delivery through the link
    Then the item leaves the stock permanently
    And the departure and both confirmations appear in the item history

  Scenario: Item no longer in stock
    Given the item "REF-0042" has already left the association
    When the member tries to redistribute it
    Then the message "This item is no longer in stock" is shown
    And nothing is recorded
```

```gherkin
Feature: Search the stock (US21)

  Scenario: Search by property
    Given the stock contains table "T1" 1.2 m wide in the garde-meuble
    And table "T2" 0.8 m wide in a dépôt-vente
    And table "T3" 1.5 m wide that has already been redistributed
    When the member searches category "Tables" with width greater than 1 m
    Then only "T1" is listed with its reference and location
    And the result is shown in under 2 seconds

  Scenario: No result
    When the member searches the keyword "piano"
    Then the message "No item found" is shown
```

## Critical validation of the AI output

We reread every AI output and compared it with the specification (CDC) and with our own analysis of the project. The AI did serious and careful work (it flags many points to validate on its own), but we found several problems. *In this section, the numbers RF, RNF, US and Q refer to the AI output, not to the FR/F numbers of this page.*

### Ambiguous requirements

1. **RF11 — Final departure through a dépôt-vente.** RF11 lists the dépôt-vente as a final departure. Yet in step 2 and in US12, the AI itself explains that an item left at a dépôt-vente can still be taken back by the association, so it contradicts itself from one step to the next. We must decide whether the dépôt-vente is a storage place or a departure (Q07/Q08), because the answer changes the data model, the search and the statistics.
2. **RF02 — The “quantity”.** RF02 asks to record “the nature and the quantity” of the item, while in step 3 we chose the rule “one offer = one item”. The quantity field therefore no longer has a clear meaning (the AI itself points this out in the criteria of US02). We must either remove the field or allow several identical items per offer (Q01).
3. **RF07 — When the item enters the stock.** “Turn an accepted offer into a stock item” does not say whether the item is available before it has been transported. A member could promise on the phone an item that has not arrived yet.

### Missing requirements

- **Shuttle sheets.** The CDC asks to print shuttle sheets (*fiches navettes*, i.e. transport sheets) for the reception of a donation and for its redistribution. Our initial analysis included them (FR10), but the AI forgot them: no requirement from RF01 to RF23 and no user story mentions them. We propose to add: “**RF24** — The system must allow printing the reception shuttle sheet and the redistribution shuttle sheet of an item.”
- **Item traceability.** It is one of the main objectives of the CDC, yet no requirement lets the user view the full path of an item (offer, acceptance, moves, departure, with their dates). RF09 only gives the current state, and the history of moves was left as an open question (Q09).
- **Restore and authentication.** RF22 covers backups but not restoring them. RNF06 requires authentication and RF01 mentions a “logged-in member”, but no functional requirement describes logging in or managing accounts.

### Where these points stand in our specification

- Shuttle sheets: covered by FR10, F1.6, F2.11 and US11, US20.
- Traceability: covered by FR08, F2.10, US19 and the append-only **HistoryEvent** class.
- Restore and authentication: covered by FR09, F5.2, F5.6, F5.7 and US01–US03, US25.
- Dépôt-vente: decided — a departure that can be taken back until the sale (F2.7, F2.13).
- Quantity: decided — an offer has 1 to n lines, and each unit becomes its own item (F1.1, F1.4).
- Entry into the stock: decided — items are created only when the carrier confirms delivery to the storage place (F1.4).

### AI proposal that needs validation

The AI proposed confirming orders through a secure SMS/email link, and gave figures that are not in the spec (search under 2 seconds, session timeout). These are reasonable but must be validated with the association: some donors or beneficiaries may have no smartphone or email, and the figures were not requested.

### Improvement to the specification

Rewrite sections 2.2 to 2.4 (Pentium with 32 MB, 800×600, mono-poste, Windows 7) as web-application constraints; write the missing “Fichier” and “Évolution” sections; add the double-verification rule; and add a property field per category (e.g. dimensions) so that search by properties is possible.

# PART2 : Design

## Architecture in 3 layers :

- **Presentation layer** (browser): HTML pages and forms served by the Python framework (Django templates or Flask/Jinja), one menu per module: Offers, Stock, Search, Statistics, Administration. It also includes the public **confirmation page** that secondary actors open through their personal link.
- **Business layer** (services): `AuthService`, `OfferService`, `ConfirmationService`, `StockService`, `RedistributionService`, `SearchService`, `StatisticsService`, `PdfService`, `BackupService`. This layer holds the rules: unique reference, double verification, only items in stock can leave, every action is written to the history.
- **Data layer**: the classes below, mapped to tables in PostgreSQL or MySQL through the ORM (Django ORM or SQLAlchemy). Transactions guarantee unique references and safe concurrent use.
- **External services**: SMS/email gateway that sends confirmation links; scheduled job for automatic backups.

## Classes (attributes and methods) :

| Class | Attributes | Methods |
| --- | --- | --- |
| **Member** | id, username, password_hash, full_name, phone, is_active, last_login | log_in(password), log_out(), change_password(old, new), deactivate() |
| **Donor** | id, name, phone, address | offers() |
| **Order** (abstract) | id, created_by: Member, confirmations: list[Confirmation], expires_at (= sending date + 7 days) | request_confirmations(), all_confirmed(), on_refusal(party), expire(), required_parties() (abstract) |
| **OfferLine** | id, category: Category, nature, quantity (≥ 1), description, properties | create_items() → list[Item] (one item per unit) |
| **Offer**, inherits Order | reception_date, lines: list[OfferLine], status (IN_PROGRESS, AWAITING_CONFIRMATION, CONFIRMED, RECEIVED, REFUSED, EXPIRED), acceptance_date, donor: Donor, planned_location: StorageLocation, transport: Transport | add_line(line), accept(member, details), refuse(member), is_complete(), required_parties(), receive() → list[Item] |
| **Confirmation** | id, party_type (DONOR, CARRIER, BENEFICIARY, CONSIGNMENT_SHOP, BUYER), party_name, contact, token, status (PENDING, CONFIRMED, REFUSED, EXPIRED), sent_at, answered_at, expires_at | send(), confirm(token), refuse(token, reason), is_expired() |
| **Item** (don) | reference, category: Category, description, properties (e.g. width), entry_date, status (IN_STOCK, RESERVED, AT_CONSIGNMENT, LEFT), current_location: StorageLocation, line: OfferLine | generate_reference() (class method), move_to(location, member), reserve(), release(), leave(), take_back(member), history() |
| **Category** | id, name, parent: Category | subcategories() |
| **StorageLocation** | id, name, address, kind (GARDE_MEUBLE, DEPOT_VENTE) | items_in_stock() |
| **ConsignmentShop** (dépôt-vente), inherits StorageLocation | phone, email | pending_sales() |
| **Transport** | id, date, carriers: list[Carrier], vehicles: list[Vehicle] | add_carrier(carrier), add_vehicle(vehicle) |
| **Carrier** / **Vehicle** | Carrier: id, name, phone · Vehicle: id, plate_number, type | — |
| **Redistribution** (abstract), inherits Order | date, item: Item, status (AWAITING_CONFIRMATION, DONE, EXPIRED) | record(), complete() |
| **GardeMeubleDeparture**, inherits Redistribution | deposit_date, collector: Beneficiary | required_parties() |
| **BiannualSale**, inherits Redistribution | estimated_amount, obtained_amount, buyer_name, buyer_phone | required_parties() |
| **ConsignmentDeposit**, inherits Redistribution | shop: ConsignmentShop, deposit_date, estimated_amount, sale_date, paid_amount | record_sale(date, amount), take_back(member), required_parties() |
| **DirectGift**, inherits Redistribution | requester: Requester, beneficiary: Beneficiary, request_date, transport: Transport | required_parties() |
| **Requester** / **Beneficiary** | Requester: id, name, kind (ORGANISATION, INDIVIDUAL) · Beneficiary: id, name, phone, address | — |
| **HistoryEvent** | id, item: Item, date_time, event_type, description, member: Member, confirmation: Confirmation (optional) | — (created only, never modified or deleted) |
| **StatisticsService** | year | offers_received(), donors_count(), beneficiaries_count(), acceptance_ratio_by_category(), outflows_by_destination(), main_categories_in_stock(), stock_evolution() |
| **PdfGenerator** | — | tracking_sheet(offer), referencing_sheet(offer), shuttle_sheet(order), item_sheet(item), stock_sheet(location), statistics_report(year), annual_report(year) |
| **Backup** | id, created_at, file_path, kind (AUTO, MANUAL), checksum | create(), verify_integrity(), restore() |

**Design choices:**

- **Order** is the abstract parent of **Offer** and **Redistribution**: it holds the confirmations and the 7-day expiry, so the double-verification rule is written once.
- An **Offer** has 1 to n **OfferLines**; at delivery each unit becomes an **Item** with its own reference.
- **Redistribution** is abstract, with one subclass per destination, so each destination keeps only its own fields and its own list of parties that must confirm.
- **Confirmation** is a separate class shared by offers and redistributions: one object per party, which makes the double verification traceable.
- **HistoryEvent** is append-only: it is the item’s traceability record.
- **ConsignmentShop** inherits **StorageLocation**, so several dépôt-ventes can be added without changing the code.
- The bi-annual sale is confirmed by the **buyer**, so every redistribution has an outside party that confirms it.
- A dépôt-vente deposit puts the item in status AT_CONSIGNMENT: it counts as a departure but can be taken back until the sale is confirmed.
- The **class diagram** below is drawn from this table.

## Class diagram :

Drawn from the class table above and split into three diagrams so that the text stays readable. Colours: blue = orders and offers, green = people and parties, yellow = confirmations, orange = stock and storage, purple = redistributions, red = history. **Order** carries the double verification (confirmations, 7-day expiry) for both offers and redistributions; an **Offer** has 1..n **OfferLines**, and each unit becomes an **Item** only when it is delivered.

**Enumerations used by the diagrams:** OfferStatus = IN_PROGRESS, AWAITING_CONFIRMATION, CONFIRMED, RECEIVED, REFUSED, EXPIRED · ItemStatus = IN_STOCK, RESERVED, AT_CONSIGNMENT, LEFT · ConfirmationStatus = PENDING, CONFIRMED, REFUSED, EXPIRED · PartyType = DONOR, CARRIER, BENEFICIARY, CONSIGNMENT_SHOP, BUYER.

### Diagram 1: Offers, orders and confirmations

```mermaid
%%{init: {"fontFamily":"Arial, Helvetica, sans-serif","theme":"base","themeVariables":{"fontSize":"20px","fontFamily":"Arial, Helvetica, sans-serif","lineColor":"#455a64"}}}%%
classDiagram
direction TB
class Member {
  -username: str
  -password_hash: str
  -full_name: str
  -is_active: bool
  +log_in(password) bool
  +log_out()
  +deactivate()
}
class Donor {
  -name: str
  -phone: str
  -address: str
}
class Order {
  <<abstract>>
  -expires_at: datetime
  +request_confirmations()
  +all_confirmed() bool
  +on_refusal(party)
  +expire()
}
class Offer {
  -reception_date: date
  -acceptance_date: date
  -status: OfferStatus
  +accept(member, details)
  +refuse(member)
  +is_complete() bool
  +receive() list~Item~
}
class OfferLine {
  -nature: str
  -quantity: int
  -description: str
  +create_items() list~Item~
}
class Confirmation {
  -party_type: PartyType
  -party_name: str
  -token: str
  -status: ConfirmationStatus
  -expires_at: datetime
  +send()
  +confirm(token)
  +refuse(token, reason)
  +is_expired() bool
}
class Transport {
  -date: date
}
class Carrier {
  -name: str
  -phone: str
}
Order <|-- Offer
Member "1" --> "0..*" Order : verifies
Donor "1" -- "0..*" Offer : proposes
Offer "1" *-- "1..*" OfferLine : contains
Order "1" *-- "1..*" Confirmation : needs
Offer "1" --> "0..1" Transport
Transport "0..*" --> "1..*" Carrier
style Member fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Donor fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Carrier fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Order fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Offer fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style OfferLine fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Transport fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Confirmation fill:#fff9c4,stroke:#f9a825,stroke-width:3px,color:#4d3a00
```

### Diagram 2: Redistributions

```mermaid
%%{init: {"fontFamily":"Arial, Helvetica, sans-serif","theme":"base","themeVariables":{"fontSize":"20px","fontFamily":"Arial, Helvetica, sans-serif","lineColor":"#455a64"}}}%%
classDiagram
direction TB
class Order {
  <<abstract>>
  -expires_at: datetime
}
class Redistribution {
  <<abstract>>
  -date: date
  -status: RedistributionStatus
  +record()
  +complete()
}
class GardeMeubleDeparture {
  -deposit_date: date
  +required_parties() list
}
class BiannualSale {
  -estimated_amount: float
  -obtained_amount: float
  -buyer_name: str
  -buyer_phone: str
  +required_parties() list
}
class ConsignmentDeposit {
  -deposit_date: date
  -estimated_amount: float
  -sale_date: date
  -paid_amount: float
  +record_sale(date, amount)
  +take_back(member)
}
class DirectGift {
  -request_date: date
  +required_parties() list
}
class Requester {
  -name: str
  -kind: RequesterKind
}
class Beneficiary {
  -name: str
  -phone: str
  -address: str
}
class ConsignmentShop {
  -phone: str
  -email: str
  +pending_sales() list
}
class StorageLocation {
  -name: str
  -address: str
  -kind: LocationKind
  +items_in_stock() list~Item~
}
class Transport {
  -date: date
}
class Item {
  -reference: str
  -status: ItemStatus
}
Order <|-- Redistribution
Redistribution <|-- GardeMeubleDeparture
Redistribution <|-- BiannualSale
Redistribution <|-- ConsignmentDeposit
Redistribution <|-- DirectGift
StorageLocation <|-- ConsignmentShop
Redistribution "0..*" --> "1" Item : moves
ConsignmentDeposit "0..*" --> "1" ConsignmentShop
DirectGift "0..*" --> "1" Requester
DirectGift "0..*" --> "1" Beneficiary
DirectGift "1" --> "0..1" Transport
GardeMeubleDeparture "0..*" --> "1" Beneficiary : collector
style Order fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Redistribution fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style GardeMeubleDeparture fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style BiannualSale fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style ConsignmentDeposit fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style DirectGift fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style Requester fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Beneficiary fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style ConsignmentShop fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style StorageLocation fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style Item fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style Transport fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
```

### Diagram 3: Stock and traceability

```mermaid
%%{init: {"fontFamily":"Arial, Helvetica, sans-serif","theme":"base","themeVariables":{"fontSize":"20px","fontFamily":"Arial, Helvetica, sans-serif","lineColor":"#455a64"}}}%%
classDiagram
direction TB
class OfferLine {
  -nature: str
  -quantity: int
  +create_items() list~Item~
}
class Item {
  -reference: str
  -description: str
  -properties: dict
  -entry_date: date
  -status: ItemStatus
  +generate_reference()$ str
  +move_to(location, member)
  +reserve()
  +release()
  +leave()
  +take_back(member)
  +history() list~HistoryEvent~
}
class Category {
  -name: str
  +subcategories() list
}
class StorageLocation {
  -name: str
  -address: str
  -kind: LocationKind
  +items_in_stock() list~Item~
}
class ConsignmentShop {
  -phone: str
  -email: str
}
class HistoryEvent {
  -date_time: datetime
  -event_type: str
  -description: str
}
class Member {
  -username: str
}
class Confirmation {
  -status: ConfirmationStatus
}
OfferLine "1" --> "0..*" Item : creates at delivery
OfferLine "0..*" --> "1" Category
Item "0..*" --> "1" Category
Item "0..*" --> "1" StorageLocation : current place
StorageLocation <|-- ConsignmentShop
Item "1" *-- "0..*" HistoryEvent : history
HistoryEvent "0..*" --> "1" Member : done by
HistoryEvent "0..*" --> "0..1" Confirmation
style OfferLine fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Item fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style Category fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style StorageLocation fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style ConsignmentShop fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style HistoryEvent fill:#ffcdd2,stroke:#c62828,stroke-width:3px,color:#5a0d0d
style Member fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Confirmation fill:#fff9c4,stroke:#f9a825,stroke-width:3px,color:#4d3a00
```

### Overview: all classes in one diagram

Summary of the three diagrams above: every class with its attributes and all the relationships. The methods are in the class table and in diagrams 1 to 3. Same colours as above.

```mermaid
%%{init: {"fontFamily":"Arial, Helvetica, sans-serif","theme":"base","themeVariables":{"fontSize":"20px","fontFamily":"Arial, Helvetica, sans-serif","lineColor":"#455a64"}}}%%
classDiagram
direction TB
class Member {
  -username: str
  -password_hash: str
  -full_name: str
  -is_active: bool
}
class Donor {
  -name: str
  -phone: str
  -address: str
}
class Order {
  <<abstract>>
  -expires_at: datetime
}
class Offer {
  -reception_date: date
  -acceptance_date: date
  -status: OfferStatus
}
class OfferLine {
  -nature: str
  -quantity: int
  -description: str
  -properties: dict
}
class Confirmation {
  -party_type: PartyType
  -party_name: str
  -token: str
  -status: ConfirmationStatus
  -sent_at: datetime
  -answered_at: datetime
  -expires_at: datetime
}
class Transport {
  -date: date
}
class Carrier {
  -name: str
  -phone: str
}
class Vehicle {
  -plate_number: str
  -type: str
}
class Redistribution {
  <<abstract>>
  -date: date
  -status: RedistributionStatus
}
class GardeMeubleDeparture {
  -deposit_date: date
}
class BiannualSale {
  -estimated_amount: float
  -obtained_amount: float
  -buyer_name: str
  -buyer_phone: str
}
class ConsignmentDeposit {
  -deposit_date: date
  -estimated_amount: float
  -sale_date: date
  -paid_amount: float
}
class DirectGift {
  -request_date: date
}
class Requester {
  -name: str
  -kind: RequesterKind
}
class Beneficiary {
  -name: str
  -phone: str
  -address: str
}
class Item {
  -reference: str
  -description: str
  -properties: dict
  -entry_date: date
  -status: ItemStatus
}
class Category {
  -name: str
}
class StorageLocation {
  -name: str
  -address: str
  -kind: LocationKind
}
class ConsignmentShop {
  -phone: str
  -email: str
}
class HistoryEvent {
  -date_time: datetime
  -event_type: str
  -description: str
}
Order <|-- Offer
Order <|-- Redistribution
Redistribution <|-- GardeMeubleDeparture
Redistribution <|-- BiannualSale
Redistribution <|-- ConsignmentDeposit
Redistribution <|-- DirectGift
StorageLocation <|-- ConsignmentShop
Member "1" --> "0..*" Order : verifies
Donor "1" -- "0..*" Offer : proposes
Order "1" *-- "1..*" Confirmation : needs
Offer "1" *-- "1..*" OfferLine : contains
OfferLine "1" --> "0..*" Item : creates at delivery
Item "0..*" --> "1" Category
Item "0..*" --> "1" StorageLocation : current place
Item "1" *-- "0..*" HistoryEvent : history
Redistribution "0..*" --> "1" Item : moves
Offer "1" --> "0..1" Transport
Transport "0..*" --> "1..*" Carrier
Transport "0..*" --> "0..*" Vehicle
DirectGift "0..*" --> "1" Beneficiary
DirectGift "0..*" --> "1" Requester
GardeMeubleDeparture "0..*" --> "1" Beneficiary : collector
ConsignmentDeposit "0..*" --> "1" ConsignmentShop
HistoryEvent "0..*" --> "1" Member : done by
style Order fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Offer fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style OfferLine fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Transport fill:#bbdefb,stroke:#1565c0,stroke-width:3px,color:#0d2a4d
style Member fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Donor fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Carrier fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Vehicle fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Requester fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Beneficiary fill:#c8e6c9,stroke:#2e7d32,stroke-width:3px,color:#0f3d12
style Item fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style Category fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style StorageLocation fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style ConsignmentShop fill:#ffe0b2,stroke:#ef6c00,stroke-width:3px,color:#5a2d00
style Redistribution fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style GardeMeubleDeparture fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style BiannualSale fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style ConsignmentDeposit fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style DirectGift fill:#e1bee7,stroke:#8e24aa,stroke-width:3px,color:#3b0d47
style Confirmation fill:#fff9c4,stroke:#f9a825,stroke-width:3px,color:#4d3a00
style HistoryEvent fill:#ffcdd2,stroke:#c62828,stroke-width:3px,color:#5a0d0d
```

## Use case Diagram :

The association member logs in to the web application; every member use case needs an active session. The member records offers (with the donor), consults, edits and decides on them. Entering the acceptance details (with the carriers) includes a request for confirmations. The **secondary actors** (donor, carrier, beneficiary, dépôt-vente, buyer) have no account: they confirm or refuse their part of an order through a personal link valid **7 days**, and an order is confirmed only when both sides have confirmed it. The member follows the confirmation status, views the stock and the item history, changes storage places, redistributes items (which also includes a confirmation request) and can take an unsold item back from a dépôt-vente. The member also searches the stock, views the statistics, prints or exports PDF documents, backs up and restores the data, archives the year and manages settings and accounts. A **scheduler** (time) expires the orders that are not confirmed after 7 days and runs the automatic backups.

![uc_global.svg](Specifications%20Sheet%20in%20a%20nutshell/uc_global.svg)

# **Module 1: Offer management**

The member records an offer with 1..n offer lines (with the donor), consults and edits offers, and decides on them. Accepting extends the decision: the member enters the acceptance details, which includes requesting confirmations from the donor and the carriers (links valid 7 days). Once everyone has confirmed, the carrier confirms the delivery to the storage place, which creates the items in stock (one per unit, each with a unique reference). Offers not confirmed after 7 days expire. Offer documents can be printed.

![uc_module1.svg](Specifications%20Sheet%20in%20a%20nutshell/uc_module1.svg)

**Module 2: Stock management**

The member views the stock and the item history and changes storage places. Redistributing an item has four specialisations (garde-meuble collector, bi-annual sale, dépôt-vente deposit, direct gift) and always includes a confirmation request to the receiving party. The dépôt-vente also confirms the sale and the amount paid back; until then, the member can take an unsold item back. A redistribution not confirmed within 7 days expires and the item becomes available again.

![uc_module2.svg](Specifications%20Sheet%20in%20a%20nutshell/uc_module2.svg)

**Module 3: Search**

The member searches the stock by category, keywords or properties. Items in stock and items at a dépôt-vente that are not sold yet are shown ( “can be taken back”), and the member can open an item to see its details.

![hP1FR_8m3CRl-HHMtpFe1MuJGh0_t3XrsjsaNecQrfNZYbNRlljQYhfCm8rSulRvvNbihuEYQ5Dw4mfNrIXOGessm9nIRJs1a5MiSayHu5r5sjO4DVks-uYrVVSu5swgx8az2_pxVpeHaT4xDbwtNEaPsPvEX6n4-7XBR09P30IV1k3nHbgdi6GaVpq0BaC1KYKXxkUvLB-ZNBJASgVKs7VSyDsypT1giWc1hKDrN459vPua0GomC-Ot.png](Specifications%20Sheet%20in%20a%20nutshell/hP1FR_8m3CRl-HHMtpFe1MuJGh0_t3XrsjsaNecQrfNZYbNRlljQYhfCm8rSulRvvNbihuEYQ5Dw4mfNrIXOGessm9nIRJs1a5MiSayHu5r5sjO4DVks-uYrVVSu5swgx8az2_pxVpeHaT4xDbwtNEaPsPvEX6n4-7XBR09P30IV1k3nHbgdi6GaVpq0BaC1KYKXxkUvLB-ZNBJASgVKs7VSyDsypT1giWc1hKDrN459vPua0GomC-Ot.png)

**Module 4: Statistics**

The member selects a year to view the statistics: offers, donors, beneficiaries, outflows by destination and stock evolution. The statistics can be printed or exported as PDF.

![hP4nQyCm48Lt_ug7kxH3sWwTIWX9Mx853053HiM-k2AoP4vd4bFwtoivfL49sQ95-DvtxvrFSo-AfMzDPcWd40VMpQUWraoLQ6SplzUsKwnQTAhQguRMCXX2b9Lj32M0qPPaw0YTCqFuIBLjQ6xOzRP-TyOnxfx7an0rxLHlPEci_2BByIJ8WjaTheczfqfvmbS6l5r92uhZclY_1t0P2go5c5pydqlrEybLbJY-KMhYUzxmpRopqwZv.svg](Specifications%20Sheet%20in%20a%20nutshell/hP4nQyCm48Lt_ug7kxH3sWwTIWX9Mx853053HiM-k2AoP4vd4bFwtoivfL49sQ95-DvtxvrFSo-AfMzDPcWd40VMpQUWraoLQ6SplzUsKwnQTAhQguRMCXX2b9Lj32M0qPPaw0YTCqFuIBLjQ6xOzRP-TyOnxfx7an0rxLHlPEci_2BByIJ8WjaTheczfqfvmbS6l5r92uhZclY_1t0P2go5c5pydqlrEybLbJY-KMhYUzxmpRopqwZv.svg)

**Module 5: Administration**

The member logs in and out, backs up and restores the data, and archives the year with an annual report. The member also manages the settings and user accounts.

![hPB1Rjim38RlVWeYEsVOPPUX2EewxJOiMO4aUm3MOboXicXGrBfWsBlFPbf4RT1R1HYYy7_aJnA-J8gYkGzLeBs2CeZlxXMS5shLSwpIWuy32lOmOFk07Mtr40Wc6MCNg022ZwI7WM3WS1WVfNOt9dV2ERg60mjy-6Id81pjCGUzuQXFo8sT0gb5-F4jCITgCH7yhG2ktd0R5HP7yh86mBafm5P9YATvpjL_XI-sol9EhaNTquRVhNPr.svg](Specifications%20Sheet%20in%20a%20nutshell/hPB1Rjim38RlVWeYEsVOPPUX2EewxJOiMO4aUm3MOboXicXGrBfWsBlFPbf4RT1R1HYYy7_aJnA-J8gYkGzLeBs2CeZlxXMS5shLSwpIWuy32lOmOFk07Mtr40Wc6MCNg022ZwI7WM3WS1WVfNOt9dV2ERg60mjy-6Id81pjCGUzuQXFo8sT0gb5-F4jCITgCH7yhG2ktd0R5HP7yh86mBafm5P9YATvpjL_XI-sol9EhaNTquRVhNPr.svg)

## Sequence Diagram 1: Record and Decide on an Offer

The member records an offer with 1..n offer lines; the donor is created if unknown and the offer is saved as *“En cours de traitement”*. The member then decides: *Non* (kept for the statistics), *En cours* (later decision) or *Oui*. If the acceptance details are complete, the `ConfirmationService` creates one confirmation per party (donor, each carrier) with a link valid 7 days, and the offer waits for confirmation. The three layers are shown as coloured boxes.

```mermaid
sequenceDiagram
    title Sequence 1 – Record and decide on an offer
    actor M as Association member
    box rgb(235,242,250) Presentation layer
        participant V as OfferView
    end
    box rgb(240,248,236) Business layer
        participant OS as OfferService
        participant CS as ConfirmationService
    end
    box rgb(250,244,232) Data layer
        participant DB as Database (ORM)
    end
    participant N as SMS / email gateway

    M->>V: Fill in the offer form (donor + 1..n offer lines)
    V->>OS: create_offer(donor_data, lines)
    OS->>DB: find Donor by phone
    alt donor not found
        OS->>DB: save new Donor
    end
    OS->>DB: save Offer (IN_PROGRESS) + OfferLines + HistoryEvent
    OS-->>V: offer created
    V-->>M: "Offer recorded (in progress)"

    M->>V: Set acceptance (Oui / Non / En cours) + details
    V->>OS: decide(offer_id, decision, details)
    alt Non
        OS->>DB: offer.refuse(member) → REFUSED (kept for statistics)
        OS-->>V: offer refused
    else En cours de traitement
        OS-->>V: offer kept for a later decision
    else Oui
        OS->>OS: offer.is_complete()
        alt details incomplete
            OS-->>V: missing fields
            V-->>M: highlight missing fields (offer stays IN_PROGRESS)
        else details complete
            OS->>DB: offer.accept(member, details)
            OS->>CS: request_confirmations(offer)
            loop for each required party (donor, each carrier)
                CS->>DB: save Confirmation (PENDING, token, expires_at = now + 7 days)
                CS->>N: send personal link
            end
            CS->>DB: offer status → AWAITING_CONFIRMATION
            OS-->>V: waiting for confirmations
            V-->>M: "Waiting for the donor and the carriers (7 days)"
        end
    end
```

## Sequence Diagram 2: Double Verification of an Order

A secondary actor opens their personal link. An expired or invalid link is rejected. A refusal sends the order back to the member; a confirmation is recorded in the history, and when all parties have confirmed, the order becomes a **confirmed order**. For an offer, the carrier then confirms the delivery and one item per unit is created in the stock with a unique reference. Every day, a scheduled job expires the orders still waiting after 7 days (hidden from the lists, kept for the statistics, reserved items released).

```mermaid
sequenceDiagram
    title Sequence 2 – Double verification of an order (offer or redistribution)
    actor P as Secondary actor (donor, carrier, beneficiary, dépôt-vente, buyer)
    box rgb(235,242,250) Presentation layer
        participant CP as ConfirmationPage
    end
    box rgb(240,248,236) Business layer
        participant CS as ConfirmationService
        participant OS as OfferService / RedistributionService
    end
    box rgb(250,244,232) Data layer
        participant DB as Database (ORM)
    end
    actor M as Association member
    participant T as Scheduler (daily job)

    P->>CP: Open personal link (token)
    CP->>CS: load(token)
    CS->>DB: find Confirmation by token
    alt invalid token or expires_at passed
        CS-->>CP: link not valid
        CP-->>P: "This link has expired"
    else link valid
        CP-->>P: show order summary
        P->>CP: Confirm or refuse
        alt refuse
            CS->>DB: confirmation REFUSED + HistoryEvent
            CS->>OS: order.on_refusal(party)
            OS->>DB: offer → IN_PROGRESS / redistribution cancelled, item released
            OS-->>M: notify: party refused
        else confirm
            CS->>DB: confirmation CONFIRMED (answered_at) + HistoryEvent
            CS->>OS: order.all_confirmed()?
            opt all parties confirmed
                OS->>DB: order → confirmed order (offer CONFIRMED / redistribution DONE)
                OS-->>M: notify: order confirmed
            end
        end
    end

    Note over P,DB: Offer only – the carrier later confirms the delivery to the storage place
    P->>CP: Confirm delivery (carrier link)
    CP->>OS: receive(offer)
    loop for each OfferLine, for each unit (quantity)
        OS->>DB: Item.generate_reference() (inside a transaction)
        OS->>DB: save Item (IN_STOCK) + HistoryEvent "entered stock"
    end
    OS->>DB: offer → RECEIVED

    T->>CS: check_expired() (every day)
    CS->>DB: find orders still waiting after 7 days
    loop for each expired order
        CS->>DB: pending confirmations → EXPIRED, order.expire() + HistoryEvent
        Note right of DB: hidden from the lists to process, kept for statistics, a reserved item becomes available again
    end
```

## Sequence Diagram 3: Redistribute an Item / Take It Back

The member records an item leaving the association. The system first checks that the item is still in stock, then the member chooses one of four destinations. The item becomes *RESERVED* and the receiving party gets a confirmation link (same flow as Sequence 2). Once confirmed, the item becomes *LEFT*, except at a dépôt-vente where it becomes *AT_CONSIGNMENT* and can still be taken back until the sale:

- **Garde-meuble:** deposit date and the collector (who confirms).
- **Bi-annual sale:** estimated amount, amount obtained and the buyer (who confirms).
- **Dépôt-vente:** shop chosen from a list, deposit date and estimated amount; the shop later confirms the sale and the amount paid back.
- **Direct gift:** requester, beneficiary (who confirms) and transport details.

```mermaid
sequenceDiagram
    title Sequence 3 – Redistribute an item / take it back from a dépôt-vente
    actor M as Association member
    box rgb(235,242,250) Presentation layer
        participant V as StockView
    end
    box rgb(240,248,236) Business layer
        participant RS as RedistributionService
        participant CS as ConfirmationService
        participant PDF as PdfService
    end
    box rgb(250,244,232) Data layer
        participant DB as Database (ORM)
    end

    M->>V: Select an item and choose "Redistribution d'un don"
    V->>RS: start(item_ref)
    RS->>DB: load Item
    alt item not IN_STOCK
        RS-->>V: error
        V-->>M: "This item is no longer in stock"
    else item in stock
        V-->>M: choose the destination
        M->>V: destination + its data
        alt Garde-meuble (hand over to a collector)
            V->>RS: record GardeMeubleDeparture(deposit_date, collector)
        else Bi-annual sale
            V->>RS: record BiannualSale(estimated, obtained, buyer)
        else Dépôt-vente
            V->>RS: record ConsignmentDeposit(shop, deposit_date, estimated)
        else Direct gift
            V->>RS: record DirectGift(requester, beneficiary, transport)
        end
        RS->>DB: save redistribution (AWAITING_CONFIRMATION)
        RS->>DB: item.reserve() → RESERVED + HistoryEvent
        RS->>CS: request_confirmations(redistribution)
        Note over CS: same confirmation flow as Sequence 2 (links valid 7 days)
        RS->>PDF: shuttle_sheet(redistribution)
        PDF-->>V: redistribution shuttle sheet (A4 PDF)
        V-->>M: "Waiting for confirmation"
    end
    Note over M,DB: When confirmed – dépôt-vente: item → AT_CONSIGNMENT (departure, still searchable) – other destinations: item → LEFT

    opt Take back an unsold item from a dépôt-vente
        M->>V: "Take back" on an item at a dépôt-vente
        V->>RS: take_back(item_ref)
        RS->>DB: load Item and its ConsignmentDeposit
        alt item already sold
            RS-->>V: error
            V-->>M: "This item has been sold"
        else not sold
            RS->>DB: item.take_back(member) → IN_STOCK at the garde-meuble + HistoryEvent
            V-->>M: "Item back in stock"
        end
    end
```

## Sequence Diagram 4: Search for an Item

This diagram shows how a member searches the stock when someone phones in with a need. The member enters criteria (category, keywords, or properties such as size). The system searches the items in stock (including reserved ones) and the items at a dépôt-vente that are not sold yet, and returns a sorted list with each item’s reference, description, location and status.

- **No result:** a “no item found” message is shown.
- **Results found:** the member can select an item to see its full details.

```mermaid
sequenceDiagram
    title Sequence 4 – Search for an item
    actor M as Association member
    box rgb(235,242,250) Presentation layer
        participant V as SearchView
    end
    box rgb(240,248,236) Business layer
        participant SS as SearchService
    end
    box rgb(250,244,232) Data layer
        participant DB as Database (ORM)
    end

    M->>V: Enter criteria (category, keywords, properties e.g. width > 1 m)
    V->>SS: search(criteria)
    SS->>SS: validate criteria
    SS->>DB: query Items with status IN_STOCK, RESERVED or AT_CONSIGNMENT matching the criteria
    DB-->>SS: matching items
    SS->>SS: sort by category then reference
    SS-->>V: results (reference, description, location, status)
    alt no result
        V-->>M: "No item found"
    else results found
        V-->>M: sorted list (dépôt-vente items marked "can be taken back", reserved items marked)
        opt member opens an item
            M->>V: select item
            V->>SS: details(item_ref)
            SS->>DB: load Item + HistoryEvents
            V-->>M: item details and full history
        end
    end
```

## Sequence Diagram 5: View and Print Statistics

This diagram shows how a member views the yearly statistics. After choosing a year, the system gathers the data from the database:

- number of offers received, accepted and expired per category,
- number of donors and beneficiaries,
- outflows (volume and value) by destination,
- stock status and evolution.

```mermaid
sequenceDiagram
    title Sequence 5 – View and export the statistics
    actor M as Association member
    box rgb(235,242,250) Presentation layer
        participant V as StatisticsView
    end
    box rgb(240,248,236) Business layer
        participant ST as StatisticsService
        participant PDF as PdfService
    end
    box rgb(250,244,232) Data layer
        participant DB as Database (ORM)
    end

    M->>V: Choose a year
    V->>ST: compute(year)
    ST->>DB: offers received / accepted / expired per category
    ST->>DB: number of donors and beneficiaries
    ST->>DB: outflows (volume and value) by destination
    ST->>DB: main categories in stock, stock evolution
    DB-->>ST: aggregated data
    ST-->>V: statistics of the year
    V-->>M: tables and charts
    opt Print / Export
        M->>V: select all or part of the statistics, click "Print / Export"
        V->>PDF: statistics_report(year, sections)
        PDF-->>V: A4 PDF
        V-->>M: download / print the PDF
    end
```

## Sequence Diagram 6: Back Up Data (server)

The database lives on the server, so backups are made there. Every night a scheduled job exports the database, writes the backup file on the server's backup storage and checks its integrity (checksum). A member can also create and download a manual backup from the Administration menu.

- **Success:** the backup is recorded; for a manual backup, the file is downloaded and “Backup completed” is shown with the date.
- **Failure** (export error, full storage, corrupted file): the automatic job logs the error, retries once and alerts the members; a manual backup shows an error message asking to try again.

```mermaid
sequenceDiagram
    title Sequence 6 – Back up the data (server)
    participant T as Scheduler (nightly job)
    actor M as Association member
    box rgb(235,242,250) Presentation layer
        participant V as AdministrationView
    end
    box rgb(240,248,236) Business layer
        participant BS as BackupService
    end
    box rgb(250,244,232) Data layer
        participant DB as Database
        participant FS as Backup storage (server)
    end

    T->>BS: create(kind = AUTO)
    BS->>DB: export (dump) the database
    BS->>FS: write backup file
    BS->>BS: verify_integrity() (checksum)
    alt backup valid
        BS->>DB: save Backup record (date, file, checksum)
    else backup failed
        BS->>BS: log the error and retry once
        BS-->>M: alert e-mail to the members
    end

    M->>V: "Download a backup" (Administration)
    V->>BS: create(kind = MANUAL)
    BS->>DB: export the database
    BS->>FS: write backup file
    BS->>BS: verify_integrity()
    alt valid
        BS->>DB: save Backup record
        BS-->>V: file ready
        V-->>M: download the backup file + "Backup completed" with date
    else error
        BS-->>V: error
        V-->>M: "Backup failed, please try again"
    end
```

## Activity diagram :

The old single diagram described a desktop application (launch, load database, File menu). It is replaced by three smaller activity diagrams for the web application.

### Activity 1: Session and navigation

The member opens the application in a browser and logs in. From the main menu, the member chooses a module; after each action the session continues until the member logs out or the session expires after inactivity.

```mermaid
flowchart TD
    S(( )):::start --> A1["Open the web application in a browser"]
    A1 --> A2["Enter username and password"]
    A2 --> D1{"Valid credentials?"}
    D1 -- no --> A3["Show 'Invalid username or password'"] --> A2
    D1 -- yes --> A4["Open session, show main menu"]
    A4 --> D2{"Module?"}
    D2 -- Offers --> M1["Manage offers (see activity 2)"]
    D2 -- Stock --> M2["View stock, change place,<br/>redistribute, take back (see activity 3)"]
    D2 -- Search --> M3["Search by category, keywords, properties<br/>(stock + dépôt-ventes)"]
    D2 -- Statistics --> M4["Choose a year, view,<br/>print / export PDF"]
    D2 -- Administration --> M5["Backup / restore, annual report,<br/>settings and accounts"]
    M1 & M2 & M3 & M4 & M5 --> J{"Log out, or session<br/>inactive too long?"}
    J -- no --> D2
    J -- yes --> E1["Close the session"] --> E(( )):::stop
    classDef start fill:#111,stroke:#111
    classDef stop fill:#111,stroke:#111,stroke-width:5px
```

### Activity 2: Life cycle of an offer (double verification)

```mermaid
flowchart TD
    S(( )):::start --> B1["Member: record the offer<br/>(donor + 1..n offer lines)"]
    B1 --> B2["Status: En cours de traitement"]
    B2 --> D1{"Member: acceptance?"}
    D1 -- Non --> B3["Status: refused<br/>(kept for the statistics)"] --> E1(( )):::stop
    D1 -- En cours --> B4["Wait for a later decision"] --> D1
    D1 -- Oui --> B5["Member: enter acceptance details<br/>(dates, carriers, vehicles, place)"]
    B5 --> D2{"Details complete?"}
    D2 -- no --> B4
    D2 -- yes --> B6["System: send personal links to the donor<br/>and the carriers (valid 7 days)"]
    B6 --> B7["Status: En attente de confirmation"]
    B7 --> D3{"Answers within 7 days?"}
    D3 -- a party refuses --> B8["Member is notified"] --> B2
    D3 -- "7 days, not all confirmed" --> B9["Status: expired<br/>(hidden from the lists, kept for statistics)"] --> E2(( )):::stop
    D3 -- all parties confirm --> B10["Confirmed order"]
    B10 --> B11["Carrier: confirm delivery<br/>to the storage place"]
    B11 --> B12["System: create one item per unit,<br/>each with a unique reference (IN_STOCK)"]
    B12 --> B13["Print the A4 item sheets"] --> E3(( )):::stop
    classDef start fill:#111,stroke:#111
    classDef stop fill:#111,stroke:#111,stroke-width:5px
```

### Activity 3: Redistribution of an item

```mermaid
flowchart TD
    S(( )):::start --> C1["Member: select an item"]
    C1 --> D0{"Item IN_STOCK?"}
    D0 -- no --> C0["Show 'no longer in stock'"] --> E0(( )):::stop
    D0 -- yes --> D1{"Destination?"}
    D1 -- Garde-meuble --> C2["Deposit date + collector"]
    D1 -- Bi-annual sale --> C3["Estimated / obtained amount + buyer"]
    D1 -- Dépôt-vente --> C4["Dépôt-vente, deposit date, estimated amount"]
    D1 -- Direct gift --> C5["Requester, beneficiary, transport"]
    C2 & C3 & C4 & C5 --> C6["Item RESERVED, link sent to the receiving<br/>party (valid 7 days), shuttle sheet printed"]
    C6 --> D2{"Answer within 7 days?"}
    D2 -- "refused or 7 days passed" --> C7["Redistribution cancelled,<br/>item back IN_STOCK"] --> E1(( )):::stop
    D2 -- confirmed --> D3{"Dépôt-vente?"}
    D3 -- no --> C8["Item LEFT (final departure)"] --> E2(( )):::stop
    D3 -- yes --> C9["Item AT_CONSIGNMENT<br/>(counted as departure, still searchable)"]
    C9 --> D4{"What happens first?"}
    D4 -- "dépôt-vente confirms sale + amount" --> C8
    D4 -- "a person needs it: member takes it back" --> C10["Item back IN_STOCK at the garde-meuble<br/>(move recorded in history)"] --> E3(( )):::stop
    classDef start fill:#111,stroke:#111
    classDef stop fill:#111,stroke:#111,stroke-width:5px
```