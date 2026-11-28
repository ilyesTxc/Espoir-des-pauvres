# Step 1: classes with no rules (data only)

**Asked:** Category, StorageLocation, ConsignmentShop, Carrier, Vehicle, Transport, Donor,
Requester, Beneficiary, each with a model, a factory and tests that save and read it back.
`items_in_stock()` is left for Step 6.

**Implemented:**
- `Category.subcategories()` returns direct children only (not grandchildren).
- `Transport.add_carrier()` / `add_vehicle()`: adding the same object twice keeps one entry.
- `Donor.offers()` returns the donor's offers (relation already exists; the Offer rules are Step 4).
- `ConsignmentShop.kind` defaults to DEPOT_VENTE when not given.
- Factories in `tests/factories.py`; tests in `tests/test_step01_reference_data.py`.

**Left as NotImplementedError on purpose:** `StorageLocation.items_in_stock` (Step 6),
`ConsignmentShop.pending_sales` (Step 7, needs ConsignmentDeposit).

**Questions for the team (not guessed):**
1. Must a `ConsignmentShop` always have kind DEPOT_VENTE (enforced), or only by default (current)?
2. Should a category be prevented from being its own ancestor (cycle)? Not in the reference.
3. Should a carrier or vehicle be unavailable on a date when already used by another transport?
   Not in the reference; only `Vehicle.plate_number` is unique.
4. Are `Donor`, `Beneficiary` and `Requester` names unique? Currently no (two people can share a name).
5. `Donor.offers()` returns a queryset, not a list. OK for the services?

**Result:** ruff clean, 36 tests green, coverage 91 percent.
