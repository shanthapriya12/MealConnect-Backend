import io

import qrcode
from django.core import signing
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.models import FoodRequest
from rewards.models import RewardTransaction
from .models import Delivery, DeliveryLocation
from .serializers import DeliverySerializer, DeliveryLocationSerializer


QR_SALT = "mealconnect.delivery.confirmation"


class IsVolunteer(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "VOLUNTEER"


class VolunteerDeliveryListView(generics.ListAPIView):
    serializer_class = DeliverySerializer
    permission_classes = [permissions.IsAuthenticated, IsVolunteer]

    def get_queryset(self):
        return (
            Delivery.objects.select_related(
                "volunteer",
                "food_request__receiver",
                "food_request__food_listing",
            )
            .filter(volunteer=self.request.user)
            .order_by("-created_at")
        )


class DonorDeliveryListView(generics.ListAPIView):
    serializer_class = DeliverySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != "DONOR":
            return Delivery.objects.none()
        return (
            Delivery.objects.select_related(
                "volunteer", "food_request__receiver", "food_request__food_listing"
            )
            .filter(food_request__food_listing__donor=self.request.user)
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
            raise ValidationError({"detail": "Food request and volunteer are required."})

        with transaction.atomic():
            try:
                food_request = FoodRequest.objects.select_for_update().select_related(
                    "food_listing"
                ).get(
                    pk=food_request_id,
                    food_listing__donor=request.user,
                    status=FoodRequest.RequestStatus.ACCEPTED,
                )
            except FoodRequest.DoesNotExist:
                raise ValidationError({"food_request": "Accepted request not found."})

            if food_request.food_listing.status == "COLLECTED":
                raise ValidationError({"food_request": "This food has already been delivered."})

            from accounts.models import User
            try:
                volunteer = User.objects.get(
                    pk=volunteer_id, role="VOLUNTEER", is_active=True
                )
            except User.DoesNotExist:
                raise ValidationError({"volunteer": "Active volunteer not found."})

            if Delivery.objects.filter(food_request=food_request).exists():
                raise ValidationError({"food_request": "A delivery is already assigned."})

            delivery = Delivery.objects.create(
                food_request=food_request, volunteer=volunteer
            )

        return Response(DeliverySerializer(delivery).data, status=status.HTTP_201_CREATED)


class DeliveryStatusUpdateView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsVolunteer]

    def post(self, request, pk):
        new_status = request.data.get("status", "").upper()
        allowed_transitions = {
            "ASSIGNED": ["ACCEPTED", "CANCELLED"],
            "ACCEPTED": ["PICKED_UP", "CANCELLED"],
            "PICKED_UP": ["IN_TRANSIT"],
            # DELIVERED is intentionally excluded. Only receiver QR verification
            # can complete a delivery.
            "IN_TRANSIT": [],
        }

        with transaction.atomic():
            try:
                delivery = Delivery.objects.select_for_update().get(
                    pk=pk, volunteer=request.user
                )
            except Delivery.DoesNotExist:
                return Response({"detail": "Delivery not found."}, status=status.HTTP_404_NOT_FOUND)

            if new_status not in allowed_transitions.get(delivery.status, []):
                raise ValidationError({
                    "status": "This status change is not allowed. The receiver must verify the delivery QR."
                })

            delivery.status = new_status
            if new_status == "PICKED_UP":
                delivery.pickup_time = timezone.now()
            delivery.notes = request.data.get("notes", delivery.notes)
            delivery.save()

            if new_status == "CANCELLED":
                DeliveryLocation.objects.filter(delivery=delivery).update(is_sharing=False)

        return Response(DeliverySerializer(delivery).data)


class DeliveryQrView(APIView):
    """Return a QR image containing a signed, delivery-specific confirmation token."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, pk):
        delivery = get_object_or_404(
            Delivery.objects.select_related(
                "food_request__receiver", "food_request__food_listing", "volunteer"
            ),
            pk=pk,
        )

        user = request.user
        allowed = (
            (user.role == "DONOR" and delivery.food_request.food_listing.donor_id == user.id)
            or (user.role == "RECEIVER" and delivery.food_request.receiver_id == user.id)
            or (user.role == "VOLUNTEER" and delivery.volunteer_id == user.id)
        )
        if not allowed:
            raise PermissionDenied("You cannot access this delivery QR code.")

        if delivery.status in ["DELIVERED", "CANCELLED"]:
            raise ValidationError("This delivery is already closed.")

        token = signing.dumps(
            {"delivery_id": delivery.id, "receiver_id": delivery.food_request.receiver_id},
            salt=QR_SALT,
        )
        image = qrcode.make(token)
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        return HttpResponse(buffer.getvalue(), content_type="image/png")


class VerifyDeliveryQrView(APIView):
    """Only the intended receiver can complete an in-transit delivery."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role != "RECEIVER":
            raise PermissionDenied("Only the receiver can verify delivery.")

        token = request.data.get("token", "").strip()
        if not token:
            raise ValidationError({"token": "A scanned QR token is required."})

        try:
            payload = signing.loads(token, salt=QR_SALT, max_age=7 * 24 * 60 * 60)
        except signing.BadSignature:
            raise ValidationError({"token": "This QR code is invalid or has expired."})

        with transaction.atomic():
            try:
                delivery = Delivery.objects.select_for_update().select_related(
                    "food_request__food_listing"
                ).get(
                    pk=payload.get("delivery_id"),
                    food_request__receiver=request.user,
                )
            except (Delivery.DoesNotExist, TypeError, ValueError):
                raise ValidationError({"token": "This QR code does not belong to your delivery."})

            if payload.get("receiver_id") != request.user.id:
                raise ValidationError({"token": "This QR code belongs to another receiver."})

            if delivery.status != "IN_TRANSIT":
                raise ValidationError({"detail": "Only an in-transit delivery can be verified."})

            food_request = delivery.food_request
            listing = food_request.food_listing

            delivery.status = "DELIVERED"
            delivery.delivered_time = timezone.now()
            delivery.save(update_fields=["status", "delivered_time", "updated_at"])

            food_request.status = FoodRequest.RequestStatus.COMPLETED
            food_request.save(update_fields=["status", "updated_at"])

            # A delivered listing is permanently closed to new requests.
            listing.status = "COLLECTED"
            listing.servings = 0
            listing.save(update_fields=["status", "servings", "updated_at"])

            # Close any other outstanding requests for the same food listing.
            other_requests = FoodRequest.objects.filter(
                food_listing=listing
            ).exclude(pk=food_request.pk).exclude(
                status__in=[
                    FoodRequest.RequestStatus.REJECTED,
                    FoodRequest.RequestStatus.CANCELLED,
                    FoodRequest.RequestStatus.COMPLETED,
                ]
            )
            other_ids = list(other_requests.values_list("id", flat=True))
            other_requests.update(status=FoodRequest.RequestStatus.CANCELLED)
            Delivery.objects.filter(food_request_id__in=other_ids).exclude(
                status__in=["DELIVERED", "CANCELLED"]
            ).update(status="CANCELLED")
            DeliveryLocation.objects.filter(
                delivery_id__in=other_ids
            ).update(is_sharing=False)

            DeliveryLocation.objects.filter(delivery=delivery).update(is_sharing=False)
            RewardTransaction.objects.get_or_create(
                delivery=delivery,
                defaults={
                    "donor": listing.donor,
                    "points": 10,
                    "description": "Points earned for successful food donation",
                },
            )

        return Response({
            "message": "Delivery verified successfully.",
            "delivery": DeliverySerializer(delivery).data,
            "food_status": listing.status,
        })


class VolunteerLocationUpdateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, delivery_id):
        if request.user.role != "VOLUNTEER":
            raise PermissionDenied("Only volunteers can share delivery locations.")

        delivery = get_object_or_404(
            Delivery, id=delivery_id, volunteer=request.user
        )
        if delivery.status not in ["ACCEPTED", "PICKED_UP", "IN_TRANSIT"]:
            raise ValidationError("Location sharing is not available for this delivery status.")

        serializer = DeliveryLocationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        location, _ = DeliveryLocation.objects.update_or_create(
            delivery=delivery,
            defaults={
                "latitude": serializer.validated_data["latitude"],
                "longitude": serializer.validated_data["longitude"],
                "is_sharing": True,
            },
        )
        return Response({
            "message": "Location updated successfully.",
            "delivery_id": delivery.id,
            "location": DeliveryLocationSerializer(location).data,
        })


class ReceiverLiveLocationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, delivery_id):
        delivery = get_object_or_404(
            Delivery.objects.select_related("food_request__food_listing", "volunteer"),
            id=delivery_id,
        )
        user = request.user
        allowed = (
            (user.role == "RECEIVER" and delivery.food_request.receiver_id == user.id)
            or (user.role == "DONOR" and delivery.food_request.food_listing.donor_id == user.id)
        )
        if not allowed:
            raise PermissionDenied("You cannot view this delivery location.")

        try:
            location = delivery.live_location
        except DeliveryLocation.DoesNotExist:
            raise ValidationError("The volunteer has not shared a location yet.")

        if not location.is_sharing:
            raise ValidationError("Location sharing has stopped.")

        return Response({
            "delivery_id": delivery.id,
            "volunteer": delivery.volunteer.username,
            "delivery_status": delivery.status,
            "location": DeliveryLocationSerializer(location).data,
        })
