from django.contrib import admin

# Register your models here.
from .models import Reservation,Inventory,Product
admin.site.register(Reservation)
admin.site.register(Inventory)
admin.site.register(Product)