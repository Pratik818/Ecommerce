from django.db import models

# Create your models here.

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
