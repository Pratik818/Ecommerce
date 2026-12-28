from django.core.management.base import BaseCommand,CommandError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from inventory.models import Inventory, Reservation
class Command(BaseCommand):
    help = "Expire overdue reservations and release their stock."
    def handle(self, *args, **options):
        overdue = Reservation.objects.filter(
            status="HELD",
            expires_at__lte=timezone.now(),
        )
        expired_count = 0
        for reservation_id, product_id in overdue.values_list("pk", "product_id"):
             with transaction.atomic():
                changed = overdue.filter(
                    pk=reservation_id,
                    product_id=product_id,
                ).update(status="EXPIRED")
                if not changed:
                    continue

                released = Inventory.objects.filter(product_id=product_id).update(
                    available_units=F("available_units") + 1,
                )
                if not released:
                    raise CommandError(
                        f"No inventory row for reservation {reservation_id}."
                    )
                expired_count += 1
        self.stdout.write(f"Expired {expired_count} reservation(s).")

