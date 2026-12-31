from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination

from .models import Order
from .serializers import OrderSerializer
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser

from .serializers import OrderStatusSerializer
class OrderPagination(PageNumberPagination):
    page_size = 10
class CustomerOrderMixin:

    permission_classes = [IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return (
            Order.objects
            .filter(reservation__user=self.request.user)
            .select_related("reservation__product")
            .order_by("-created_at", "-id")
        )

class MyOrdersAPIView(CustomerOrderMixin, ListAPIView):

    pagination_class = OrderPagination


class OrderDetailAPIView(CustomerOrderMixin, RetrieveAPIView):

    lookup_url_kwarg = "order_id"

class OrderStatusAPIView(APIView):

    permission_classes = [IsAdminUser]

    next_status = {
        "PLACED": "SHIPPED",
        "SHIPPED": "DELIVERED",
    }

    def patch(self, request, order_id):

        serializer = OrderStatusSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        target = serializer.validated_data["status"]

        with transaction.atomic():

            order = get_object_or_404(
                Order.objects.select_for_update(),
                pk=order_id
            )

            if order.status != target:

                if self.next_status.get(order.status) != target:
                    return Response(
                        {
                            "message": (
                                f"Cannot change {order.status} to {target}."
                            )
                        },
                        status=status.HTTP_409_CONFLICT
                    )

                order.status = target
                order.save(update_fields=["status"])

        return Response(OrderSerializer(order).data)