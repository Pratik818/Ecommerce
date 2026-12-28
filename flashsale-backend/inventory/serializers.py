from rest_framework import serializers
from .models import Product

class ProductSerializer(serializers.ModelSerializer):
    available_units = serializers.IntegerField(source="inventory.available_units", read_only=True)
    total_units = serializers.IntegerField(source="inventory.total_units", read_only=True)

    class Meta:
        model=Product
        fields=['sku','name','price','available_units','total_units']

class ReservationInputSerializer(serializers.Serializer):
    sku=serializers.CharField(max_length=100)
