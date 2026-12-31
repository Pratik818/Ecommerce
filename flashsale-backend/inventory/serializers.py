from rest_framework import serializers
from .models import Product, Reservation


class ProductSerializer(serializers.ModelSerializer):
    available_units = serializers.IntegerField(
        source="inventory.available_units", read_only=True
    )
    total_units = serializers.IntegerField(
        source="inventory.total_units", read_only=True
    )

    class Meta:
        model = Product
        fields = ["sku", "name", "price", "available_units", "total_units"]


class ReservationInputSerializer(serializers.Serializer):
    sku = serializers.CharField(max_length=100)
    idempotency_key = serializers.UUIDField(required=False)


class ReservationHistorySerializer(serializers.ModelSerializer):
    reservation_id = serializers.IntegerField(source="id", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = Reservation

        fields = [
            "reservation_id",
            "sku",
            "product_name",
            "status",
            "created_at",
            "expires_at",
        ]

class ProductQuerySerializer(serializers.Serializer):
    in_stock_only = serializers.BooleanField(
        default=False
    )
    ordering = serializers.ChoiceField(
        choices=["name", "-name", "price", "-price"],
        default="name"
    )
