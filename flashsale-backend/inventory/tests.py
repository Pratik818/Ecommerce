from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import StringIO
from threading import Barrier
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from inventory.models import Inventory, Product, Reservation
from inventory.services import create_reservation


class ExpireReservationsTests(TestCase):
    def test_releases_one_unit_and_can_be_rerun(self):
        user = get_user_model().objects.create_user(username="buyer")
        product = Product.objects.create(sku="ONE-UNIT", name="Test", price="10.00")
        inventory = Inventory.objects.create(
            product=product,
            available_units=1,
            total_units=1,
        )

        first = create_reservation(product.sku, user=user)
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

        second = create_reservation(product.sku, user=user)
        self.assertTrue(second["success"])
        inventory.refresh_from_db()
        self.assertEqual(inventory.available_units, 0)


class ConfirmReservationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="buyer")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.product = Product.objects.create(
            sku="TEST-001", name="Toys", price="2000.00"
        )
        self.inventory = Inventory.objects.create(
            product=self.product,
            available_units=5,
            total_units=5,
        )
        result = create_reservation(self.product.sku, user=self.user)
        self.reservation_id = result["reservation_id"]
        self.url = f"/api/reservations/{self.reservation_id}/confirm/"

    def test_confirm_reservation(self):
        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reservation_id"], self.reservation_id)
        self.assertEqual(response.json()["status"], "CONFIRMED")
        reservation = Reservation.objects.get(pk=self.reservation_id)
        self.assertEqual(reservation.status, "CONFIRMED")
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.available_units, 4)

    def test_confirm_twice(self):
        first = self.client.post(self.url)
        second = self.client.post(self.url)

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.json()["status"], "CONFIRMED")
        self.assertEqual(second.json(), first.json())
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.available_units, 4)

    def test_expired_reservation(self):
        Reservation.objects.filter(pk=self.reservation_id).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )

        self.assertEqual(self.client.post(self.url).status_code, 409)
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.available_units, 4)

        call_command("expire_reservations", stdout=StringIO())
        self.assertEqual(self.client.post(self.url).status_code, 409)
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.available_units, 5)

    def test_unknown_reservation(self):
        missing_id = self.reservation_id + 1
        response = self.client.post(f"/api/reservations/{missing_id}/confirm/")

        self.assertEqual(response.status_code, 404)

    def test_anonymous_requests_are_rejected(self):
        anonymous = APIClient()
        response = anonymous.post("/api/reserve/", {"sku": self.product.sku})
        self.assertEqual(response.status_code, 401)
        self.assertEqual(anonymous.post(self.url).status_code, 401)
        self.assertEqual(Reservation.objects.get().status, "HELD")
        self.inventory.refresh_from_db()
        self.assertEqual(self.inventory.available_units, 4)

    def test_another_user_cannot_confirm(self):
        other = get_user_model().objects.create_user(username="other")
        self.client.force_authenticate(user=other)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertEqual(Reservation.objects.get().status, "HELD")

    def test_legacy_reservation_cannot_be_claimed(self):
        Reservation.objects.filter(pk=self.reservation_id).update(user=None)
        self.assertEqual(self.client.post(self.url).status_code, 404)
        self.assertEqual(Reservation.objects.get().status, "HELD")

    def test_jwt_identifies_owner_even_if_request_supplies_another_user(self):
        other = get_user_model().objects.create_user(username="other")
        password = uuid4().hex
        self.user.set_password(password)
        self.user.save(update_fields=["password"])
        client = APIClient()
        login = client.post(
            "/api/login/", {"username": self.user.username, "password": password}
        )
        self.assertEqual(login.status_code, 200)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {login.json()['access']}")
        response = client.post(
            "/api/reserve/", {"sku": self.product.sku, "user": other.pk}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        reservation = Reservation.objects.get(pk=response.json()["reservation_id"])
        self.assertEqual(reservation.user_id, self.user.pk)
        confirmed = client.post(f"/api/reservations/{reservation.pk}/confirm/")
        self.assertEqual(confirmed.status_code, 200)
        self.assertEqual(confirmed.json()["status"], "CONFIRMED")


class ReservationConcurrencyTests(TransactionTestCase):
    def test_concurrent_requests_cannot_oversell(self):
        product = Product.objects.create(sku="FLASH", name="Toy", price="10.00")
        inventory = Inventory.objects.create(
            product=product, available_units=5, total_units=5
        )
        customers = 100
        buyers = [
            get_user_model().objects.create_user(username=f"buyer-{i}")
            for i in range(customers)
        ]
        # Let all clients start together, each with its own database connection.
        start = Barrier(customers, timeout=30)

        def reserve(buyer):
            client = APIClient()
            client.force_authenticate(user=buyer)
            try:
                start.wait()
                response = client.post(
                    "/api/reserve/", {"sku": product.sku}, content_type="application/json"
                )
                return response.status_code, response.json()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=customers) as pool:
            futures = [pool.submit(reserve, buyer) for buyer in buyers]
            results = [future.result() for future in futures]

        created = [body["reservation_id"] for code, body in results if code == 201]
        sold_out = [body for code, body in results if code == 409]
        self.assertEqual(len(created), 5)
        self.assertEqual(len(sold_out), 95)
        for body in sold_out:
            self.assertEqual(body["message"], "Product is sold out")

        inventory.refresh_from_db()
        self.assertEqual(inventory.available_units, 0)
        reservations = Reservation.objects.filter(product=product)
        self.assertEqual(reservations.count(), 5)
        held_ids = reservations.filter(status="HELD").values_list("pk", flat=True)
        self.assertCountEqual(created, held_ids)


class ReservationRollbackTests(TransactionTestCase):
    def test_reservation_failure_rollback(self):
        user = get_user_model().objects.create_user(username="buyer")
        product = Product.objects.create(
            sku="ROLLBACK-001", name="Test Product", price="2000.00"
        )
        inventory = Inventory.objects.create(
            product=product, available_units=5, total_units=5
        )
        print("Before:", inventory.available_units)

        def simulate_failure(**kwargs):
            # Check the real stock deduction before failing the reservation insert.
            inventory.refresh_from_db()
            print("During:", inventory.available_units)
            self.assertEqual(inventory.available_units, 4)
            raise IntegrityError("Reservation creation failed")

        with patch.object(Reservation.objects, "create", side_effect=simulate_failure):
            with self.assertRaisesRegex(IntegrityError, "Reservation creation failed"):
                create_reservation(product.sku, user=user)

        inventory.refresh_from_db()
        print("After:", inventory.available_units)
        self.assertEqual(inventory.available_units, 5)
        self.assertFalse(Reservation.objects.filter(product=product).exists())


class ReservationIdempotencyTests(TransactionTestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="buyer")
        product = Product.objects.create(sku="A", name="Toy", price="100.00")
        self.stock = Inventory.objects.create(
            product=product, available_units=1, total_units=1
        )
        self.key = str(uuid4())

    def reserve(self, sku="A", key=None, user=None):
        client = APIClient()
        client.force_authenticate(user=user or self.user)
        return client.post(
            "/api/reserve/",
            {"sku": sku, "idempotency_key": self.key if key is None else key},
            content_type="application/json",
        )

    def test_same_key_returns_same_reservation(self):
        first = self.reserve()
        retry = self.reserve()

        self.assertEqual(first.status_code, 201)
        self.assertEqual(retry.status_code, 200)
        self.assertEqual(retry.json(), first.json())
        self.assertEqual(Reservation.objects.count(), 1)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.available_units, 0)

    def test_same_key_different_product(self):
        other = Product.objects.create(sku="B", name="Book", price="50.00")
        stock = Inventory.objects.create(
            product=other, available_units=1, total_units=1
        )

        self.assertEqual(self.reserve().status_code, 201)
        self.assertEqual(self.reserve(sku="B").status_code, 409)
        self.assertFalse(Reservation.objects.filter(product=other).exists())
        stock.refresh_from_db()
        self.assertEqual(stock.available_units, 1)

    def test_same_key_is_independent_for_different_users(self):
        other = get_user_model().objects.create_user(username="other")
        self.stock.available_units = self.stock.total_units = 2
        self.stock.save()
        first = self.reserve()
        second = self.reserve(user=other)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 201)
        for user, response in [(self.user, first), (other, second)]:
            reservation = Reservation.objects.get(user=user, idempotency_key=self.key)
            self.assertEqual(response.json()["reservation_id"], reservation.pk)
            self.assertEqual(self.reserve(user=user).json(), response.json())
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.available_units, 0)

    def test_sold_out_does_not_save_new_key(self):
        self.assertEqual(self.reserve().status_code, 201)
        new_key = str(uuid4())

        self.assertEqual(self.reserve(key=new_key).status_code, 409)
        self.assertFalse(
            Reservation.objects.filter(idempotency_key=new_key).exists()
        )

    def test_invalid_key(self):
        self.assertEqual(self.reserve(key="bad-key").status_code, 400)
        self.assertFalse(Reservation.objects.exists())
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.available_units, 1)

    def test_simultaneous_retries(self):
        start = Barrier(10, timeout=15)

        def send(_):
            try:
                start.wait()
                return self.reserve()
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=10) as pool:
            responses = list(pool.map(send, range(10)))

        codes = [response.status_code for response in responses]
        self.assertCountEqual(codes, [201] + [200] * 9)
        reservation = Reservation.objects.get()
        self.assertEqual(str(reservation.idempotency_key), self.key)
        for response in responses:
            self.assertEqual(response.json()["reservation_id"], reservation.pk)
        self.stock.refresh_from_db()
        self.assertEqual(self.stock.available_units, 0)
