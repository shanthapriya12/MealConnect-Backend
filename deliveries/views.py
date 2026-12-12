
from django.db import transaction
from django.utils import timezone
from rewards.models import RewardTransaction
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Delivery
from .serializers import DeliverySerializer
from orders.models import FoodRequest
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Delivery, DeliveryLocation
from .serializers import DeliveryLocationSerializer


class IsVolunteer(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == "VOLUNTEER"
        )


class VolunteerDeliveryListView(generics.ListAPIView):
    serializer_class = DeliverySerializer
    permission_classes = [permissions.IsAuthenticated, IsVolunteer]

    def get_queryset(self):
        return (
            Delivery.objects
            .select_related(
                "volunteer",
                "food_request__receiver",
                "food_request__food_listing"
            )
            .filter(volunteer=self.request.user)
            .order_by("-created_at")
        )


class DeliveryAssignmentView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role != "DONOR":
            raise PermissionDenied("Only donors can assign deliveries.")

        food_request_id = request.data.get("food_request")
        volunteer_id = request.data.get("volunteer")

        if not food_request_id or not volunteer_id:
            raise ValidationError({
                "detail": "Food request and volunteer are required."
            })

        with transaction.atomic():
            try:
                food_request = FoodRequest.objects.select_related(
                    "food_listing"
                ).get(
                    pk=food_request_id,
                    food_listing__donor=request.user,
                    status=FoodRequest.RequestStatus.ACCEPTED
                )
            except FoodRequest.DoesNotExist:
                raise ValidationError({
                    "food_request": "Accepted request not found."
                })

            try:
                from accounts.models import User
                volunteer = User.objects.get(
                    pk=volunteer_id,
                    role="VOLUNTEER",
                    is_active=True
                )
            except User.DoesNotExist:
                raise ValidationError({
                    "volunteer": "Active volunteer not found."
                })

            if Delivery.objects.filter(food_request=food_request).exists():
                raise ValidationError({
                    "food_request": "A delivery is already assigned."
                })

            delivery = Delivery.objects.create(
                food_request=food_request,
                volunteer=volunteer
            )

        return Response(
            DeliverySerializer(delivery).data,
            status=status.HTTP_201_CREATED
        )


class DeliveryStatusUpdateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsVolunteer]

    def post(self, request, pk):
        new_status = request.data.get("status", "").upper()

        allowed_transitions = {
            "ASSIGNED": ["ACCEPTED", "CANCELLED"],
            "ACCEPTED": ["PICKED_UP", "CANCELLED"],
            "PICKED_UP": ["IN_TRANSIT"],
            "IN_TRANSIT": ["DELIVERED"],
        }

        with transaction.atomic():
            try:
                delivery = Delivery.objects.select_for_update().get(
                    pk=pk,
                    volunteer=request.user
                )
            except Delivery.DoesNotExist:
                return Response(
                    {"detail": "Delivery not found."},
                    status=status.HTTP_404_NOT_FOUND
                )

            if new_status not in allowed_transitions.get(delivery.status, []):
                raise ValidationError({
                    "status": "This delivery status change is not allowed."
                })

            delivery.status = new_status

            if new_status == "PICKED_UP":
                delivery.pickup_time = timezone.now()

            if new_status == "DELIVERED":
                delivery.delivered_time = timezone.now()

            delivery.notes = request.data.get("notes", delivery.notes)

            delivery.save()
            if new_status in ["DELIVERED", "CANCELLED"]:
                DeliveryLocation.objects.filter(
                delivery=delivery
            ).update(is_sharing=False)
            if new_status == "DELIVERED":
                RewardTransaction.objects.get_or_create(
                delivery=delivery,
                defaults={
            "donor": delivery.food_request.food_listing.donor,
            "points": 10,
            "description": "Points earned for successful food donation"
        }
    )
            if new_status == "DELIVERED":
              food_request = delivery.food_request
              food_request.status = "COMPLETED"
              food_request.save(update_fields=["status", "updated_at"])

        return Response(DeliverySerializer(delivery).data)


class VolunteerLocationUpdateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, delivery_id):
        if request.user.role != "VOLUNTEER":
            raise PermissionDenied(
                "Only volunteers can share delivery locations."
            )

        delivery = get_object_or_404(
            Delivery,
            id=delivery_id,
            volunteer=request.user
        )

        if delivery.status not in ["ACCEPTED", "PICKED_UP", "IN_TRANSIT"]:
            raise ValidationError(
                "Location sharing is not available for this delivery status."
            )

        serializer = DeliveryLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        location, created = DeliveryLocation.objects.update_or_create(
            delivery=delivery,
            defaults={
                "latitude": serializer.validated_data["latitude"],
                "longitude": serializer.validated_data["longitude"],
                "is_sharing": True,
            }
        )

        return Response({
            "message": "Location updated successfully.",
            "delivery_id": delivery.id,
            "location": DeliveryLocationSerializer(location).data,
        })


class ReceiverLiveLocationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, delivery_id):
        if request.user.role != "RECEIVER":
            raise PermissionDenied(
                "Only receivers can view volunteer locations."
            )

        delivery = get_object_or_404(
            Delivery,
            id=delivery_id,
            food_request__receiver=request.user
        )

        try:
            location = delivery.live_location
        except DeliveryLocation.DoesNotExist:
            raise ValidationError(
                "The volunteer has not shared a location yet."
            )

        if not location.is_sharing:
            raise ValidationError(
                "Location sharing has stopped."
            )

        return Response({
            "delivery_id": delivery.id,
            "volunteer": delivery.volunteer.username,
            "delivery_status": delivery.status,
            "location": DeliveryLocationSerializer(location).data,
        })

