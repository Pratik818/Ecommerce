from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from inventory.models import Inventory, Product, Reservation
from inventory.services import create_reservation


class ExpireReservationsTests(TestCase):
    def test_releases_one_unit_and_can_be_rerun(self):
        product = Product.objects.create(sku="ONE-UNIT", name="Test", price="10.00")
        inventory = Inventory.objects.create(
            product=product,
            available_units=1,
            total_units=1,
        )

        first = create_reservation(product.sku)
        self.assertTrue(first["success"])
        reservation = Reservation.objects.get(pk=first["reservation_id"])
        inventory.refresh_from_db()
        self.assertEqual(inventory.available_units, 0)

        reservation.expires_at = timezone.now() - timedelta(seconds=1)
        reservation.save(update_fields=["expires_at"])

        call_command("expire_reservations", stdout=StringIO())
        reservation.refresh_from_db()
        inventory.refresh_from_db()
        self.assertEqual(reservation.status, "EXPIRED")
        self.assertEqual(inventory.available_units, 1)

        call_command("expire_reservations", stdout=StringIO())
        inventory.refresh_from_db()
        self.assertEqual(inventory.available_units, 1)

        second = create_reservation(product.sku)
        self.assertTrue(second["success"])
        inventory.refresh_from_db()
        self.assertEqual(inventory.available_units, 0)