from rest_framework import serializers
from .models import Order

class OrderSerializer(serializers.ModelSerializer):
    order_id=serializers.UUIDField(source="id",read_only=True)
    reservation_id=serializers.IntegerField(read_only=True)
    sku = serializers.CharField(
        source="reservation.product.sku",
        read_only=True
    )
    product_name = serializers.CharField(
        source="reservation.product.name",
        read_only=True
    )
    class Meta:
        model = Order

        fields = [
            "order_id",
            "reservation_id",
            "sku",
            "product_name",
            "unit_price",
            "status",
            "created_at"
        ]

class OrderStatusSerializer(serializers.Serializer):

    status = serializers.ChoiceField(
        choices=Order.STATUS_CHOICES
    )