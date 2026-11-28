# Step 3: Confirmation

**Asked:** `Confirmation` with `send`, `confirm(token)`, `refuse(token, reason)`, `is_expired`;
7-day expiry tested with freezegun; the gateway that sends the link replaced by a fake in tests.

**Answers from the team (applied):**
1. A token works once: a second use raises `AlreadyAnswered`.
2. The first answer is final (no confirm after refuse, no refuse after confirm).
3. The link is sent by SMS and by email.
4. After 7 days the offer drops if nobody confirmed. In this step: confirm/refuse/send after
   7 days raise `LinkExpired` and the confirmation becomes EXPIRED. Dropping the offer itself is
   `Order.expire` (Step 4) and the daily `check_expired` (Step 5).
5. A wrong token and an unknown token give the same `InvalidToken`. The token is checked first,
   so a wrong token learns nothing about the state (answered, expired). Compared in constant time.

**Second round of answers (applied):**
1. Email fields for the communication procedure: `Donor.email`, `Carrier.email`,
   `Beneficiary.email`, `BiannualSale.buyer_email` (`ConsignmentShop.email` already existed);
   `AuthService.create_member(..., email="")` for the member (Django's own `email` field).
2. The refusal reason is text typed by the party and **emailed to the association member**. It is
   required (1 to 1000 characters, spaces trimmed): `InvalidReason` otherwise.
3. **SMS dropped (paid): emails only.** `Confirmation.contact` is now the party's email address
   (an `EmailField`); the temporary `Confirmation.email` field was removed again. Everything about
   SMS (backend, per-channel failure handling) was removed.
4. **Email is the usual channel but not strictly required**: with no email address the link is
   available in a notification panel of the web application. Considered making emails mandatory
   (a non-blank constraint on every party and on `Member`), then reverted to optional on this
   clarification. **Panel built (backend only)**, see "Notification panel" below.
5. If the email cannot be sent: `send()` raises `DeliveryFailed` and `sent_at` stays empty. A failure
   to email the member about a refusal is logged and never undoes the refusal.
6. Messages in French or English (`NOTIFICATION_LANGUAGE`, default `fr`; `app/messages.py`).
   Provider notes: `docs/notification-providers.md`.

**Additions outside the reference (to check):**
- `Confirmation.refusal_reason`; `Donor/Carrier/Beneficiary.email`; `BiannualSale.buyer_email`.
- `app/gateways.py`: `DjangoEmailGateway` (Django's email backend, SMTP through `EMAIL_*` env vars),
  chosen by the `NOTIFICATION_GATEWAY` setting; tests use `tests/fakes.py::FakeGateway`.
- Settings: `NOTIFICATION_GATEWAY`, `NOTIFICATION_LANGUAGE`, `CONFIRMATION_LINK_BASE_URL`, `EMAIL_*`.
- Exceptions: `ConfirmationError` > `InvalidToken`, `AlreadyAnswered`, `LinkExpired`,
  `InvalidReason`, `DeliveryFailed`.
- `OrderFactory` (plain base order) so confirmations can be tested before `Offer` is implemented.
- Migrations: 0003 added `Confirmation.email` and `refusal_reason`; 0004 removes `email` again,
  makes `contact` an email address and adds the party email fields.

**Notification panel (added at the team's request, not in the reference):**
- Model `Notification` (recipient member, kind, confirmation, title, message, link, created_at,
  read_at; migration 0005) and `NotificationService` (`for_member`, `unread_count`,
  `pending_links`, `mark_read`, `mark_all_read`). Enum `NotificationKind`: LINK_TO_DELIVER, REFUSAL.
  Counts: 24 models, 10 services.
- A confirmation without email: `send()` no longer raises; it puts the link in the panel of the
  member who created the order (one entry per confirmation, no duplicates) and leaves `sent_at`
  empty. `NoContactDetails` was removed.
- A refusal always goes to the panel (with the reason), and is also emailed when the member has an
  email. A failed email never removes the panel entry or the refusal.
- A member sees and changes only their own notifications (`Notification.DoesNotExist` otherwise).
- `pending_links` = links not answered and not expired yet.
- **Assumptions to confirm** (the questions were not answered): the panel is the association
  member's (parties have no account); it holds links without email and all refusals; a link whose
  email provider fails is NOT copied to the panel (the error is raised instead).
- Not built: the web page of the panel, marking an entry read when its confirmation is answered,
  purging old notifications.

**Not done here on purpose:** looking a confirmation up by token (`ConfirmationService.load`,
Step 5); telling the order about a refusal (`Order.on_refusal`, Step 4); history events (Step 6).

**Open questions:**
1. Which SMTP provider and which sender address/domain? (see `docs/notification-providers.md`)
2. Panel assumptions above: correct? Should a link whose email failed also appear in the panel?
3. Django 6.1 warns that `EMAIL_BACKEND` will be replaced by `MAILERS`; CI pins Django >= 5.2,
   so we keep `EMAIL_BACKEND` for now.
4. `is_expired` is true exactly 7 days after creation (not on day 7 + 1 second). OK?

**Result:** ruff and bandit clean, 183 tests green (MySQL and SQLite), confirmation.py 99 percent.
