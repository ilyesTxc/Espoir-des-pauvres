# Email provider (emails only)

**Decision (2026-11-28): no SMS.** SMS to Tunisia is paid (reported prices range from about 0.05 to
0.28 USD per message, and a sender ID needs registering: see the
[Twilio Tunisia guidelines](https://www.twilio.com/en-us/guidelines/tn/sms)), so every notification
goes out by email only.

Used by Step 3: the personal confirmation link is emailed to the secondary party, and a refusal
reason is emailed to the association member who created the order.

## How it is wired

Django's email backend, nothing to code. In `Backend/.env`:

```
EMAIL_HOST=smtp.your-provider.com
EMAIL_PORT=587
EMAIL_HOST_USER=...
EMAIL_HOST_PASSWORD=...
DEFAULT_FROM_EMAIL=L'espoir des Pauvres <no-reply@your-domain.tn>
NOTIFICATION_LANGUAGE=fr        # or en
```

Without `EMAIL_HOST` the emails are only printed in the console (development).
Any SMTP provider works. [Brevo](https://www.brevo.com/transactional-email-service/) advertises a
permanent free tier of about 300 emails a day (check its pricing page); other free options are
compared in [Mailtrap's list](https://mailtrap.io/blog/free-smtp-servers/) and
[SendLayer's list](https://sendlayer.com/blog/best-transactional-email-services/).
A charity sending a few confirmations per offer fits a free tier.

For emails to reach the inbox and not the spam folder, the sending domain needs **SPF and DKIM**
records (the provider explains how). Using a Gmail address as sender is possible for tests only.

## Consequences of "email only"

- Email is the **usual** channel, but not an absolute requirement: when a party has no email
  address, the personal link goes to the **notification panel** of the association member who
  created the order (backend: `Notification` and `NotificationService`; the web page comes with the
  views and frontend). The member passes the link on. Refusals also go to that panel.
- `Confirmation.contact` is the party's **email address**.
- Donors, carriers and beneficiaries have an `email` field; the bi-annual sale has `buyer_email`
  (all optional, so that the panel can be used when there is none).
- The association member should have an email address on their account to receive refusals.
- Phone numbers stay in the data (they are in the reference) but nothing is sent to them.
