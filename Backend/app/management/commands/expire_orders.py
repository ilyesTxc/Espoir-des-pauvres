"""python manage.py expire_orders: the daily check of sequence diagram 2 (cron, once a day)."""

from django.core.management.base import BaseCommand

from app.services import ConfirmationService


class Command(BaseCommand):
    help = (
        "Expire the offers and redistributions still waiting for answers 7 days after their links "
        "were sent (ConfirmationService.check_expired). Run it every day."
    )

    def handle(self, *args, **options):
        expired = ConfirmationService().check_expired()
        self.stdout.write(f"{len(expired)} order(s) expired.")
        for order in expired:
            self.stdout.write(f"  {order.label}")
