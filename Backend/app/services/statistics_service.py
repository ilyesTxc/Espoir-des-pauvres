"""Business service: the yearly statistics (sequence diagram 5, `compute(year)`).

Sequence 5 lists: offers received / accepted / expired per category; number of donors and
beneficiaries; outflows (volume and value) by destination; main categories in stock; stock
evolution. Step 12 adds the refused offers and the items entered. Expired and refused orders are
never deleted, so they are counted.

Definitions used (the reference does not give them; each open point is a TODO(question)):
- An offer belongs to the year of its reception date; a redistribution to the year of its date.
  TODO(question): or the year of the decision / of the confirmation?
- What became of an offer is its status today: accepted = the double verification is complete
  (CONFIRMED, RECEIVED); refused = the member said "Non" (REFUSED); expired = 7 days without every
  answer (EXPIRED); pending = everything else (IN_PROGRESS, AWAITING_CONFIRMATION). The four add up
  to the offers received.
  TODO(question): is an offer "accepted" when the member says "Oui" (it may still expire), or only
  when every party has confirmed (current)?
- The stock at a date: the items entered on or before that day that have not left (no LEFT entry
  in their history by then). Items at a dépôt-vente are in it, as in the stock by place (answer 4
  of Step 6).
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal

from django.db.models import Count, Q, Sum
from django.utils import timezone

from app import clock
from app.enums import HistoryEventType, OfferStatus, RedistributionDestination, RedistributionStatus
from app.labels import label
from app.models import (
    BiannualSale,
    Category,
    ConsignmentDeposit,
    DirectGift,
    Donor,
    GardeMeubleDeparture,
    HistoryEvent,
    Item,
    Offer,
)

ACCEPTED = (OfferStatus.CONFIRMED, OfferStatus.RECEIVED)
PENDING = (OfferStatus.IN_PROGRESS, OfferStatus.AWAITING_CONFIRMATION)
DESTINATIONS = (
    (RedistributionDestination.GARDE_MEUBLE, GardeMeubleDeparture),
    (RedistributionDestination.BIANNUAL_SALE, BiannualSale),
    (RedistributionDestination.DEPOT_VENTE, ConsignmentDeposit),
    (RedistributionDestination.DIRECT_GIFT, DirectGift),
)
# The parts of the statistics, in the order of sequence 5: key -> title (page and PDF).
PARTS = {
    "offers": "Offres reçues et leur suite",
    "categories": "Offres par catégorie",
    "people": "Donateurs et bénéficiaires",
    "items": "Objets entrés en stock",
    "outflows": "Sorties par type de redistribution",
    "stock": "Principales catégories en stock",
    "evolution": "Évolution du stock",
}
MONTHS = (
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
)  # fmt: skip


class StatisticsService:
    """Business service: yearly statistics (see the module docstring for the definitions)."""

    def compute(self, year: int) -> dict:
        """Every figure of the year (sequence diagram 5)."""
        return {
            "offers": self.offers_received(year),
            "categories": self.acceptance_ratio_by_category(year),
            "donors": self.donors_count(year),
            "beneficiaries": self.beneficiaries_count(year),
            "items": self.items_entered(year),
            "outflows": self.outflows_by_destination(year),
            "stock": self.main_categories_in_stock(year),
            "evolution": self.stock_evolution(year),
        }

    # --- offers --------------------------------------------------------------------------

    def offers_received(self, year: int) -> dict:
        """The offers received in the year and what became of them: received = accepted +
        refused + expired + pending."""
        return Offer.objects.filter(reception_date__year=year).aggregate(
            received=Count("pk"),
            accepted=Count("pk", filter=Q(status__in=ACCEPTED)),
            refused=Count("pk", filter=Q(status=OfferStatus.REFUSED)),
            expired=Count("pk", filter=Q(status=OfferStatus.EXPIRED)),
            pending=Count("pk", filter=Q(status__in=PENDING)),
        )

    def acceptance_ratio_by_category(self, year: int) -> list[dict]:
        """Per category: the offers of the year with at least one line of that category, how many
        were accepted, refused, expired, and the acceptance ratio (accepted / received).

        TODO(question): an offer with lines in two categories counts once in each; a subcategory is
        its own row (not added to its parent). Count lines or units (quantities) instead?
        """
        in_year = Q(offerline__offer__reception_date__year=year)

        def offers(extra=None):
            condition = in_year if extra is None else in_year & extra
            return Count("offerline__offer", filter=condition, distinct=True)

        rows = (
            Category.objects.annotate(
                received=offers(),
                accepted=offers(Q(offerline__offer__status__in=ACCEPTED)),
                refused=offers(Q(offerline__offer__status=OfferStatus.REFUSED)),
                expired=offers(Q(offerline__offer__status=OfferStatus.EXPIRED)),
            )
            .filter(received__gt=0)
            .order_by("name", "pk")
        )
        return [
            {
                "category": c.name,
                "received": c.received,
                "accepted": c.accepted,
                "refused": c.refused,
                "expired": c.expired,
                "ratio": c.accepted / c.received,
            }
            for c in rows
        ]

    # --- people --------------------------------------------------------------------------

    def donors_count(self, year: int) -> int:
        """Donors with at least one offer received in the year (whatever became of it)."""
        return Donor.objects.filter(offer__reception_date__year=year).distinct().count()

    def beneficiaries_count(self, year: int) -> int:
        """Different people who received an item in the year: beneficiaries of a direct gift and
        collectors at the garde-meuble, for the redistributions done (all parties confirmed).

        TODO(question): do the collectors count as beneficiaries (they are Beneficiary records)?
        Should waiting or refused redistributions count too?
        """
        done = {"status": RedistributionStatus.DONE, "date__year": year}
        gifts = DirectGift.objects.filter(**done).values_list("beneficiary_id", flat=True)
        collected = GardeMeubleDeparture.objects.filter(**done).values_list(
            "collector_id", flat=True
        )
        return len(set(gifts) | set(collected))

    # --- items ---------------------------------------------------------------------------

    def items_entered(self, year: int) -> dict:
        """The items that entered the stock in the year (one per unit delivered), by category."""
        items = Item.objects.filter(entry_date__year=year)
        by_category = (
            items.values("category__name")
            .annotate(count=Count("pk"))
            .order_by("-count", "category__name")
        )
        return {
            "total": items.count(),
            "by_category": [(row["category__name"], row["count"]) for row in by_category],
        }

    def outflows_by_destination(self, year: int) -> list[dict]:
        """Per type of redistribution: the items gone (redistributions done: all parties
        confirmed; a deposit at a dépôt-vente counts as a departure, activity diagram 3), and the
        refused, expired and waiting ones. Amounts of the done ones: estimated, and obtained
        (bi-annual sale) or paid back (dépôt-vente, once sold).

        TODO(question): which amount is "the value" of the outflows: the estimated one, the obtained
        one, or both (current)? An unsold deposit has no amount obtained yet.
        TODO(question): a deposited item counts as gone here, but stays in the stock (stock by
        place, answer 4 of Step 6). Is that the wanted reading?
        """
        rows = []
        for destination, cls in DESTINATIONS:
            in_year = cls.objects.filter(date__year=year)
            counts = in_year.aggregate(
                done=Count("pk", filter=Q(status=RedistributionStatus.DONE)),
                cancelled=Count("pk", filter=Q(status=RedistributionStatus.CANCELLED)),
                expired=Count("pk", filter=Q(status=RedistributionStatus.EXPIRED)),
                waiting=Count("pk", filter=Q(status=RedistributionStatus.AWAITING_CONFIRMATION)),
            )
            done = in_year.filter(status=RedistributionStatus.DONE)
            estimated = obtained = None
            if cls is BiannualSale:
                sums = done.aggregate(e=Sum("estimated_amount"), o=Sum("obtained_amount"))
                estimated, obtained = sums["e"] or Decimal(0), sums["o"] or Decimal(0)
            elif cls is ConsignmentDeposit:
                sums = done.aggregate(e=Sum("estimated_amount"), o=Sum("paid_amount"))
                estimated, obtained = sums["e"] or Decimal(0), sums["o"] or Decimal(0)
            rows.append(
                {"destination": destination, **counts, "estimated": estimated, "obtained": obtained}
            )
        return rows

    # --- stock ---------------------------------------------------------------------------

    def main_categories_in_stock(self, year: int) -> list[tuple[str, int]]:
        """The categories of the stock at the end of the year (today for the current year), the
        biggest first. Empty for a year not started yet.

        TODO(question): "main categories": how many? Every category is listed today, biggest first.
        """
        end = self._last_day(year)
        if end is None:
            return []
        rows = (
            self._stock_at(end)
            .values("category__name")
            .annotate(count=Count("pk"))
            .order_by("-count", "category__name")
        )
        return [(row["category__name"], row["count"]) for row in rows]

    def stock_evolution(self, year: int) -> list[dict]:
        """Month by month: items entered, items gone (LEFT), and the stock at the end of the month.
        Months not started yet are left out."""
        today = clock.today()
        months = []
        for month in range(1, 13):
            first = dt.date(year, month, 1)
            if first > today:
                break
            last = _next_month(first) - dt.timedelta(days=1)
            entered = Item.objects.filter(entry_date__range=(first, last)).count()
            left = (
                HistoryEvent.objects.filter(
                    event_type=HistoryEventType.LEFT,
                    date_time__gte=_start_of(first),
                    date_time__lt=_start_of(last + dt.timedelta(days=1)),
                )
                .values("item")
                .distinct()
                .count()
            )
            end = min(last, today)
            months.append(
                {
                    "month": month,
                    "name": MONTHS[month - 1],
                    "entered": entered,
                    "left": left,
                    "stock": self._stock_at(end).count(),
                }
            )
        return months

    # --- the parts, as tables (page and PDF) ----------------------------------------------

    def years(self) -> list[int]:
        """The years that have data, newest first (always the current year)."""
        current = clock.today().year
        dates = [
            Offer.objects.order_by("reception_date")
            .values_list("reception_date", flat=True)
            .first(),
            Item.objects.order_by("entry_date").values_list("entry_date", flat=True).first(),
        ]
        first = min([d.year for d in dates if d is not None] + [current])
        return list(range(current, first - 1, -1))

    def sections(self, year: int, parts=None) -> list[tuple[str, list[str], list[list]]]:
        """The chosen parts (all by default) as (title, column names, rows), in the order of
        sequence 5: what the page shows and what PdfService.statistics_report prints."""
        parts = [p for p in PARTS if parts is None or p in parts]
        builders = {
            "offers": self._offers_table,
            "categories": self._categories_table,
            "people": self._people_table,
            "items": self._items_table,
            "outflows": self._outflows_table,
            "stock": self._stock_table,
            "evolution": self._evolution_table,
        }
        return [(PARTS[p], *builders[p](year)) for p in parts]

    def _offers_table(self, year):
        o = self.offers_received(year)
        rows = [
            ["Reçues", o["received"]],
            ["Acceptées (confirmées par toutes les parties)", o["accepted"]],
            ["Refusées", o["refused"]],
            ["Expirées (7 jours sans toutes les réponses)", o["expired"]],
            ["En cours", o["pending"]],
        ]
        return ["Offres", "Nombre"], rows

    def _categories_table(self, year):
        rows = [
            [r["category"], r["received"], r["accepted"], r["refused"], r["expired"],
             f"{round(r['ratio'] * 100)} %"]
            for r in self.acceptance_ratio_by_category(year)
        ]  # fmt: skip
        return [
            "Catégorie",
            "Reçues",
            "Acceptées",
            "Refusées",
            "Expirées",
            "Taux d'acceptation",
        ], rows

    def _people_table(self, year):
        rows = [
            ["Donateurs", self.donors_count(year)],
            ["Bénéficiaires", self.beneficiaries_count(year)],
        ]
        return ["", "Nombre"], rows

    def _items_table(self, year):
        entered = self.items_entered(year)
        rows = [[name, count] for name, count in entered["by_category"]]
        rows.append(["Total", entered["total"]])
        return ["Catégorie", "Objets entrés"], rows

    def _outflows_table(self, year):
        rows = [
            [label(r["destination"], "destination"), r["done"], r["cancelled"], r["expired"],
             r["waiting"], _amount(r["estimated"]), _amount(r["obtained"])]
            for r in self.outflows_by_destination(year)
        ]  # fmt: skip
        headers = [
            "Type", "Sortis", "Refusées", "Expirées", "En attente",
            "Montant estimé", "Montant obtenu",
        ]  # fmt: skip
        return headers, rows

    def _stock_table(self, year):
        return ["Catégorie", "Objets en stock"], [
            list(r) for r in self.main_categories_in_stock(year)
        ]

    def _evolution_table(self, year):
        rows = [
            [m["name"], m["entered"], m["left"], m["stock"]] for m in self.stock_evolution(year)
        ]
        return ["Mois", "Entrés", "Sortis", "Stock en fin de mois"], rows

    # --- helpers -------------------------------------------------------------------------

    @staticmethod
    def _last_day(year: int) -> dt.date | None:
        today = clock.today()
        if year > today.year:
            return None
        return min(dt.date(year, 12, 31), today)

    @staticmethod
    def _stock_at(day: dt.date):
        """The items in stock at the end of `day` (see the module docstring)."""
        gone = HistoryEvent.objects.filter(
            event_type=HistoryEventType.LEFT, date_time__lt=_start_of(day + dt.timedelta(days=1))
        ).values("item")
        return Item.objects.filter(entry_date__lte=day).exclude(pk__in=gone)


def _start_of(day: dt.date) -> dt.datetime:
    """Midnight at the start of `day`, local time (Tunis)."""
    return timezone.make_aware(dt.datetime.combine(day, dt.time.min))


def _next_month(first: dt.date) -> dt.date:
    return dt.date(first.year + first.month // 12, first.month % 12 + 1, 1)


def _amount(value) -> str:
    return "—" if value is None else f"{value:.3f} DT"
