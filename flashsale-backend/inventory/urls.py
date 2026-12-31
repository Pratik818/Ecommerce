"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.urls import path
from .views import ProductDetailAPIView
from .views import ReservationCreateAPIView
from .views import ReservationConfirmAPIView
from .views import MyReservationsAPIView
from .views import ReservationCancelAPIView
from .views import ProductListAPIView

urlpatterns = [
    path("products/<str:sku>/", ProductDetailAPIView.as_view(), name="product-detail"),
    path("reserve/", ReservationCreateAPIView.as_view(), name="reservation"),
    path(
        "reservations/<int:reservation_id>/confirm/",
        ReservationConfirmAPIView.as_view(),
        name="reservation-confirm",
    ),
    path("my-reservations/", MyReservationsAPIView.as_view(), name="my-reservations"),
    path(
        "reservations/<int:reservation_id>/cancel/",
        ReservationCancelAPIView.as_view(),
        name="reservation-cancel",
    ),
    path("products/", ProductListAPIView.as_view(), name="product-list"),
]
