# Step 0: Django setup, no business code

**Asked:** Django project and one app, enums as `TextChoices`, models instead of dataclasses
(Order as a real table), injectable clock, pytest-django, factory_boy, freezegun, ruff,
coverage, bandit, GitHub Actions.

**Wrong or missing in the AI output / decisions to review:**
- The plan said the README mentions `backend/`; it did not. The README now documents `Backend/`.
- `Member` is a plain model, not yet a Django user. Step 2 must decide (`AbstractUser` per the plan).
- Money fields use `DecimalField` (reference said float). To confirm.
- `OfferLine.offer` foreign key added (implied by `Offer.lines`).
- `HistoryEvent.save()` already refuses updates; deletion rule comes in Step 6.
- Ruff rules `DJ008` forced a `__str__` on six models; long TODO comments in the service
  stubs were wrapped.

**Result:** ruff, bandit and `makemigrations --check` clean, 8 tests green, coverage 88 percent
(uncovered lines are the `NotImplementedError` stubs).
