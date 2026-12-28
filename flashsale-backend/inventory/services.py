from django.db import transaction
from django.db.models import F
from django.utils import timezone
from datetime import timedelta

from .models import Product,Inventory,Reservation

def create_reservation(sku):
    try:
        product=Product.objects.get(sku=sku)
    except Product.DoesNotExist:
        return {
            "success": False,
            "message": "Product not found",
    }

    with transaction.atomic():
        updated_rows = Inventory.objects.filter(
            product=product,
            available_units__gt=0
        ).update(
            available_units=F('available_units') - 1
        )
        if updated_rows==0:
            return {
              "success":False,
              "message":"Product is Sold Out"
            }
        reservation=Reservation.objects.create(product=product,status="HELD",expires_at=timezone.now() + timedelta(minutes=5))
          
        return{
            "success":True,
            "message":"Reservation Created Successfully",
            "reservation_id":reservation.id
        }