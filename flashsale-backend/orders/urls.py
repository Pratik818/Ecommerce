from django.urls import path

from .views import MyOrdersAPIView, OrderDetailAPIView,OrderStatusAPIView

urlpatterns = [
    path("my-orders/", MyOrdersAPIView.as_view(), name="my-orders"),
    path("orders/<uuid:order_id>/", OrderDetailAPIView.as_view(), name="order-detail"),

    path(
        "orders/<uuid:order_id>/status/",
        OrderStatusAPIView.as_view(),
        name="order-status"
    ),
]
