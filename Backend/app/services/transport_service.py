from __future__ import annotations

from django.db import transaction

from app.models import Transport


class TransportService:
    """Business service: plan a transport (date, carriers, vehicles) for an offer or a direct gift.

    Not in the reference: the pages need to create the transport they pass to OfferService.decide or
    RedistributionService.record.
    """

    def plan(self, date, carriers=(), vehicles=()) -> Transport:
        """Save a transport on `date` with its carriers and vehicles. Raises Django's
        ValidationError (no date). Whether a carrier is required is the order's rule.
        The order of the dates is the order's rule (team decision of 2026-11-29, CR-11: a
        direct gift's transport is not before its request date).
        """
        transport = Transport(date=date)
        transport.full_clean()
        with transaction.atomic():
            transport.save()
            for carrier in carriers:
                transport.add_carrier(carrier)
            for vehicle in vehicles:
                transport.add_vehicle(vehicle)
        return transport
