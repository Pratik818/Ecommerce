from django.db import models

# Create your models here.
from django.utils import timezone
from datetime import timedelta


def reservation_expiry():
    return timezone.now() + timedelta(minutes=5)

class Product(models.Model):
    sku=models.CharField(max_length=100,unique=True)
    name=models.CharField(max_length=255)
    price=models.DecimalField(max_digits=10,decimal_places=2)

    def __str__(self):
        return f"{self.name} {self.sku}"

class Inventory(models.Model):
    product=models.OneToOneField(Product,on_delete=models.CASCADE,related_name="inventory")
    available_units=models.PositiveIntegerField()
    total_units=models.PositiveIntegerField()
    def __str__(self):
        return f"{self.product.name} - {self.available_units}/{self.total_units} available"

class Reservation(models.Model):
    STATUS_CHOICES=[
        ('HELD','held'),
        ('CONFIRMED','confirmed'),
        ('EXPIRED','expired'),

    ]
    product=models.ForeignKey(Product,on_delete=models.CASCADE,related_name='reservations')
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='HELD'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    expires_at = models.DateTimeField(default=reservation_expiry)

    def __str__(self):
        return f"{self.product.name} - {self.status}"