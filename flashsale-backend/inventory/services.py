from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Inventory, Product, Reservation
from orders.models import Order


class SoldOutError(Exception):
    pass


def create_reservation(sku, idempotency_key=None, *, user):
    if not user or not user.is_authenticated:
        raise PermissionDenied

    try:
        product = Product.objects.get(sku=sku)
    except Product.DoesNotExist:
        return {"success": False, "message": "Product not found"}

    try:
        with transaction.atomic():
            created = True
            if idempotency_key is not None:
                reservation, created = Reservation.objects.get_or_create(
                    user=user,
                    idempotency_key=idempotency_key,
                    defaults={"product": product},
                )
                if reservation.product_id != product.pk:
                    return {
                        "success": False,
                        "message": "Idempotency key already used for another product",
                    }

            if created:
                updated_rows = Inventory.objects.filter(
                    product=product, available_units__gt=0
                ).update(available_units=F("available_units") - 1)
                if not updated_rows:
                    # Roll back the keyed reservation as well as the stock update.
                    raise SoldOutError

                if idempotency_key is None:
                    reservation = Reservation.objects.create(product=product, user=user)

            return {
                "success": True,
                "created": created,
                "reservation_id": reservation.pk,
                "reservation": reservation,
            }
    except SoldOutError:
        return {"success": False, "message": "Product is sold out"}


def confirm_reservation(reservation_id, *, user):
    if not user or not user.is_authenticated:
        raise PermissionDenied

    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().get(
            pk=reservation_id, user=user
        )
        if reservation.status == "CONFIRMED":
            return reservation
        if reservation.status != "HELD":
            raise ValueError("Reservation is not active")
        if reservation.expires_at <= timezone.now():
            raise ValueError("Reservation has expired")

        reservation.status = "CONFIRMED"
        reservation.save(update_fields=["status"])

        Order.objects.create(
            reservation=reservation, unit_price=reservation.product.price
        )

        return reservation


def cancel_reservation(reservation_id, *, user):
    if not user or not user.is_authenticated:
        raise PermissionDenied
    with transaction.atomic():
        reservation = Reservation.objects.select_for_update().get(
            pk=reservation_id, user=user
        )
        if reservation.status == "CANCELLED":
            return reservation

        if reservation.status != "HELD":
            raise ValueError("Only held reservations can be cancelled.")

        if reservation.expires_at <= timezone.now():
            raise ValueError("Reservation has expired.")
        reservation.status = "CANCELLED"
        reservation.save(update_fields=["status"])

        released = Inventory.objects.filter(
            product_id=reservation.product_id,
            available_units__lt=F("total_units"),
        ).update(available_units=F("available_units") + 1)
        if not released:
            raise ValueError("Could not restore stock.")
        return reservation
