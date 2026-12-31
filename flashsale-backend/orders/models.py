from django.db import models
import uuid

# Create your models here.


class Order(models.Model):
    STATUS_CHOICES = [
        ("PLACED", "Placed"),
        ("SHIPPED", "Shipped"),
        ("DELIVERED", "Delivered"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    reservation = models.OneToOneField(
        "inventory.Reservation", on_delete=models.PROTECT, related_name="order"
    )
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="PLACED")

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Order {self.id} - {self.status}"
