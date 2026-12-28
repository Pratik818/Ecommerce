from django.shortcuts import render
from rest_framework.generics import RetrieveAPIView
from inventory.models import Product
from rest_framework.decorators import APIView
from .serializers import ProductSerializer,ReservationInputSerializer
from rest_framework.response import Response
from rest_framework import status
from.services import create_reservation
from .models import Reservation
# Create your views here.

class ProductDetailAPIView(RetrieveAPIView):
    queryset=Product.objects.select_related('inventory')
    serializer_class=ProductSerializer
    lookup_field="sku"


class ReservationCreateAPIView(APIView):
    def post(self,request):
        serializer=ReservationInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                serializer.errors,
                status=status.HTTP_400_BAD_REQUEST
            )

        sku=serializer.validated_data['sku']
        result = create_reservation(sku)
        if not result["success"]:
            if result["message"] == "Product not found":
                return Response(
                    {"message": "Product not found"},
                    status=status.HTTP_404_NOT_FOUND
                )
            return Response(
                    {"message": "Product is sold out"},
                    status=status.HTTP_409_CONFLICT
                )
        reservation = Reservation.objects.get(
                id=result["reservation_id"]
            )  
        return Response(
            {
                "reservation_id": reservation.id,
                "status": reservation.status,
                "expires_at": reservation.expires_at
            },
            status=status.HTTP_201_CREATED
        )