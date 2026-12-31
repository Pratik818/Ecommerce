from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .services import cancel_reservation
from .models import Product, Reservation
from .serializers import ProductSerializer, ReservationInputSerializer
from .services import confirm_reservation, create_reservation
from rest_framework.generics import ListAPIView
from rest_framework.pagination import PageNumberPagination
from .serializers import ReservationHistorySerializer
from rest_framework.filters import SearchFilter
from rest_framework.permissions import AllowAny
from .serializers import ProductQuerySerializer


class ProductDetailAPIView(RetrieveAPIView):
    queryset = Product.objects.select_related("inventory")
    serializer_class = ProductSerializer
    lookup_field = "sku"


class ReservationCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ReservationInputSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        sku = serializer.validated_data["sku"]
        idempotency_key = serializer.validated_data.get("idempotency_key")

        result = create_reservation(sku, idempotency_key, user=request.user)
        if not result["success"]:
            return Response(
                {"message": result["message"]},
                status=(
                    status.HTTP_404_NOT_FOUND
                    if result["message"] == "Product not found"
                    else status.HTTP_409_CONFLICT
                ),
            )
        reservation = result["reservation"]
        return Response(
            {
                "reservation_id": reservation.id,
                "status": reservation.status,
                "expires_at": reservation.expires_at,
            },
            status=(
                status.HTTP_201_CREATED if result["created"] else status.HTTP_200_OK
            ),
        )


class ReservationConfirmAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, reservation_id):
        try:
            reservation = confirm_reservation(reservation_id, user=request.user)
        except Reservation.DoesNotExist:
            return Response(
                {"message": "Reservation not found"}, status=status.HTTP_404_NOT_FOUND
            )
        except ValueError as exc:
            return Response({"message": str(exc)}, status=status.HTTP_409_CONFLICT)
        order = getattr(reservation, "order", None)

        return Response(
            {
                "reservation_id": reservation.id,
                "status": reservation.status,
                "order_id": order.pk if order else None,
                "expires_at": reservation.expires_at,
            },
            status=status.HTTP_200_OK,
        )


class ReservationPagination(PageNumberPagination):
    page_size = 10


class MyReservationsAPIView(ListAPIView):

    permission_classes = [IsAuthenticated]

    serializer_class = ReservationHistorySerializer

    pagination_class = ReservationPagination

    def get_queryset(self):
        return (
            Reservation.objects.filter(user=self.request.user)
            .select_related("product")
            .order_by("-created_at", "-id")
        )


class ReservationCancelAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def post(self, request, reservation_id):

        try:
            reservation = cancel_reservation(reservation_id, user=request.user)

        except Reservation.DoesNotExist:
            return Response(
                {"message": "Reservation not found"}, status=status.HTTP_404_NOT_FOUND
            )

        except ValueError as exc:
            return Response({"message": str(exc)}, status=status.HTTP_409_CONFLICT)

        return Response(
            {"reservation_id": reservation.pk, "status": reservation.status},
            status=status.HTTP_200_OK,
        )
class ProductPagination(PageNumberPagination):
    page_size = 10


class ProductListAPIView(ListAPIView):

    permission_classes = [AllowAny]

    serializer_class = ProductSerializer

    pagination_class = ProductPagination

    filter_backends = [SearchFilter]

    search_fields = ["name", "sku"]

    def get_queryset(self):

        query = ProductQuerySerializer(
            data=self.request.query_params
        )

        query.is_valid(raise_exception=True)

        options = query.validated_data

        products = Product.objects.select_related("inventory")

        if options["in_stock_only"]:
            products = products.filter(
                inventory__available_units__gt=0
            )

        return products.order_by(
            options["ordering"], "sku"
        )