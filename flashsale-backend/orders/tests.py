from uuid import uuid4

from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from inventory.models import Product, Reservation

from .models import Order


class OrderStatusTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.buyer = users.create_user(username="buyer")
        cls.staff = users.create_user(username="staff", is_staff=True)
        product = Product.objects.create(sku="TOY", name="Toy", price="90.00")
        reservation = Reservation.objects.create(
            product=product, user=cls.buyer, status="CONFIRMED"
        )
        cls.order = Order.objects.create(reservation=reservation, unit_price=product.price)
        cls.url = f"/api/orders/{cls.order.pk}/status/"

    def change_status(self, target):
        return self.client.patch(self.url, {"status": target}, format="json")

    def test_anonymous_and_customer_updates_are_rejected(self):
        self.assertEqual(self.change_status("SHIPPED").status_code, 401)
        self.client.force_authenticate(self.buyer)
        self.assertEqual(self.change_status("SHIPPED").status_code, 403)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "PLACED")

    def test_staff_can_ship_and_deliver_with_retries(self):
        self.client.force_authenticate(self.staff)
        for target in ("SHIPPED", "SHIPPED", "DELIVERED", "DELIVERED"):
            response = self.change_status(target)
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.data["status"], target)
            self.assertEqual(response.data["order_id"], str(self.order.pk))

        self.client.force_authenticate(self.buyer)
        detail = self.client.get(f"/api/orders/{self.order.pk}/")
        self.assertEqual(detail.data["status"], "DELIVERED")
        history = self.client.get("/api/my-orders/")
        self.assertEqual(history.data["results"][0]["status"], "DELIVERED")

    def test_staff_cannot_skip_or_reverse_shipping(self):
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.change_status("DELIVERED").status_code, 409)
        self.assertEqual(self.change_status("SHIPPED").status_code, 200)
        self.assertEqual(self.change_status("PLACED").status_code, 409)
        self.assertEqual(self.change_status("DELIVERED").status_code, 200)
        self.assertEqual(self.change_status("SHIPPED").status_code, 409)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "DELIVERED")

    def test_invalid_input_and_unknown_order(self):
        self.client.force_authenticate(self.staff)
        self.assertEqual(self.client.patch(self.url, {}, format="json").status_code, 400)
        self.assertEqual(self.change_status("UNKNOWN").status_code, 400)
        response = self.client.patch(
            f"/api/orders/{uuid4()}/status/", {"status": "SHIPPED"}, format="json"
        )
        self.assertEqual(response.status_code, 404)
        self.order.refresh_from_db()
        self.assertEqual(self.order.status, "PLACED")

    def test_status_update_preserves_purchase_price(self):
        self.client.force_authenticate(self.staff)
        response = self.client.patch(
            self.url, {"status": "SHIPPED", "unit_price": "1.00"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.order.refresh_from_db()
        self.assertEqual(str(self.order.unit_price), "90.00")
