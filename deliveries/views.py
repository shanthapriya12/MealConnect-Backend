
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
from django.core import signing
from django.core.signing import BadSignature, SignatureExpired
from django.http import HttpResponse
import io
import qrcode

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import PermissionDenied, ValidationError

from .models import Delivery, DeliveryLocation
from .serializers import DeliveryLocationSerializer
from accounts.permissions import IsMealConnectAdmin


DELIVERY_CONFIRMATION_SALT = "deliveries.receiver-confirmation"
DELIVERY_CONFIRMATION_MAX_AGE = 10 * 60


def make_delivery_confirmation_token(delivery_id):
    return signing.dumps(
        {"delivery_id": delivery_id},
        salt=DELIVERY_CONFIRMATION_SALT,
        compress=True,
    )


class IsVolunteer(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and (request.user.role == "VOLUNTEER" or IsMealConnectAdmin().has_permission(request, view))
        )


class HasDeliveryRole(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and (request.user.role in ["RECEIVER", "DONOR", "VOLUNTEER"] or IsMealConnectAdmin().has_permission(request, view))
        )


def deliveries_for_user(user):
    queryset = Delivery.objects.select_related(
        "volunteer",
        "food_request__receiver",
        "food_request__food_listing__donor",
        "food_request__food_listing",
        "live_location",
    )
    if user.is_authenticated and user.role == "ADMIN" and (user.is_staff or user.is_superuser):
        return queryset
    if user.role == "RECEIVER":
        return queryset.filter(food_request__receiver=user)
    if user.role == "DONOR":
        return queryset.filter(food_request__food_listing__donor=user)
    if user.role == "VOLUNTEER":
        return queryset.filter(volunteer=user)
    return queryset.none()


class VolunteerDeliveryListView(generics.ListAPIView):
    serializer_class = DeliverySerializer
    permission_classes = [permissions.IsAuthenticated, HasDeliveryRole]

    def get_queryset(self):
        return deliveries_for_user(self.request.user).order_by("-created_at")


class DeliveryDetailView(generics.RetrieveAPIView):
    serializer_class = DeliverySerializer
    permission_classes = [permissions.IsAuthenticated, HasDeliveryRole]

    def get_queryset(self):
        return deliveries_for_user(self.request.user)


class DeliveryAssignmentView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        is_admin = IsMealConnectAdmin().has_permission(request, self)
        if request.user.role != "DONOR" and not is_admin:
            raise PermissionDenied("Only donors can assign deliveries.")

        food_request_id = request.data.get("food_request")
        volunteer_id = request.data.get("volunteer")

        if not food_request_id or not volunteer_id:
            raise ValidationError({
                "detail": "Food request and volunteer are required."
            })

        with transaction.atomic():
            try:
                lookup = {"pk": food_request_id}
                if not is_admin:
                    lookup["food_listing__donor"] = request.user
                listing_id = FoodRequest.objects.only("food_listing_id").get(**lookup).food_listing_id
            except FoodRequest.DoesNotExist:
                raise ValidationError({"food_request": "Accepted request not found."})

            from food.models import FoodListing
            FoodListing.objects.select_for_update().get(pk=listing_id)
            try:
                food_request = FoodRequest.objects.select_for_update().select_related(
                    "food_listing"
                ).get(
                    pk=food_request_id,
                    food_listing_id=listing_id,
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

            delivery = Delivery.objects.select_for_update().filter(
                food_request=food_request
            ).first()
            if delivery:
                if delivery.status != Delivery.DeliveryStatus.CANCELLED:
                    raise ValidationError({
                        "food_request": "A delivery is already assigned."
                    })
                delivery.volunteer = volunteer
                delivery.status = Delivery.DeliveryStatus.ASSIGNED
                delivery.pickup_time = None
                delivery.delivered_time = None
                delivery.notes = ""
                delivery.save(update_fields=[
                    "volunteer", "status", "pickup_time", "delivered_time",
                    "notes", "updated_at",
                ])
            else:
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
        raw_status = request.data.get("status", "")
        if not isinstance(raw_status, str):
            raise ValidationError({"status": "A valid delivery status is required."})
        new_status = raw_status.strip().upper()

        allowed_transitions = {
            "ASSIGNED": ["ACCEPTED", "CANCELLED"],
            "ACCEPTED": ["PICKED_UP", "CANCELLED"],
            "PICKED_UP": ["IN_TRANSIT"],
            # Delivery completion is receiver-confirmed through the signed QR.
            "IN_TRANSIT": [],
        }

        with transaction.atomic():
            try:
                lookup = {"pk": pk}
                if not IsMealConnectAdmin().has_permission(request, self):
                    lookup["volunteer"] = request.user
                delivery = Delivery.objects.select_for_update().get(**lookup)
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
        from accounts.models import User
        if request.user.role != User.Role.VOLUNTEER:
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
        if request.user.role not in ["RECEIVER", "DONOR"]:
            raise PermissionDenied(
                "Only the related donor or receiver can view volunteer locations."
            )

        delivery = get_object_or_404(deliveries_for_user(request.user), id=delivery_id)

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


class DeliveryQRCodeView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsVolunteer]

    def get(self, request, delivery_id):
        delivery = get_object_or_404(
            Delivery,
            pk=delivery_id,
            volunteer=request.user,
        )
        if delivery.status in [
            Delivery.DeliveryStatus.DELIVERED,
            Delivery.DeliveryStatus.CANCELLED,
        ]:
            raise ValidationError("A QR code is unavailable for this delivery.")

        token = make_delivery_confirmation_token(delivery.pk)
        qr_image = qrcode.make(token)
        image_buffer = io.BytesIO()
        qr_image.save(image_buffer, format="PNG")
        return HttpResponse(image_buffer.getvalue(), content_type="image/png")


class ReceiverDeliveryConfirmationView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.user.role != "RECEIVER":
            raise PermissionDenied("Only receivers can confirm delivery.")

        token = request.data.get("token")
        if not isinstance(token, str) or not token:
            raise ValidationError({"token": "A valid delivery QR token is required."})

        try:
            payload = signing.loads(
                token,
                salt=DELIVERY_CONFIRMATION_SALT,
                max_age=DELIVERY_CONFIRMATION_MAX_AGE,
            )
            delivery_id = payload["delivery_id"]
            if not isinstance(delivery_id, int):
                raise BadSignature("Invalid delivery identifier.")
        except (BadSignature, SignatureExpired, KeyError, TypeError):
            raise ValidationError({"token": "Invalid or expired delivery QR token."})

        # Resolve the listing through the delivery's actual request relationship,
        # then use a consistent listing-first lock order with donor acceptance.
        delivery_listing = (
            Delivery.objects.filter(
                pk=delivery_id,
                food_request__receiver=request.user,
            ).values_list("food_request__food_listing_id", flat=True).first()
        )
        if delivery_listing is None:
            raise PermissionDenied("This QR code is not for your delivery.")

        with transaction.atomic():
            from food.models import FoodListing
            listing = FoodListing.objects.select_for_update().get(pk=delivery_listing)
            try:
                delivery = (
                    Delivery.objects.select_for_update()
                    .select_related("food_request__receiver", "food_request__food_listing__donor")
                    .get(pk=delivery_id, food_request__receiver=request.user)
                )
            except Delivery.DoesNotExist:
                raise PermissionDenied("This QR code is not for your delivery.")

            if delivery.status != Delivery.DeliveryStatus.IN_TRANSIT:
                raise ValidationError({
                    "detail": "Only in-transit deliveries can be confirmed."
                })

            if listing.status == FoodListing.FoodStatus.COLLECTED:
                raise ValidationError({"detail": "This food listing has already been collected."})

            delivery.status = Delivery.DeliveryStatus.DELIVERED
            delivery.delivered_time = timezone.now()
            delivery.save(update_fields=["status", "delivered_time", "updated_at"])

            food_request = delivery.food_request
            food_request.status = FoodRequest.RequestStatus.COMPLETED
            food_request.save(update_fields=["status", "updated_at"])

            listing.status = FoodListing.FoodStatus.COLLECTED
            listing.servings = 0
            listing.save(update_fields=["status", "servings", "updated_at"])

            sibling_requests = list(
                FoodRequest.objects.select_for_update()
                .filter(
                    food_listing_id=listing.pk,
                    status__in=[
                        FoodRequest.RequestStatus.PENDING,
                        FoodRequest.RequestStatus.ACCEPTED,
                    ],
                )
                .exclude(pk=food_request.pk)
                .order_by("pk")
            )
            sibling_request_ids = [item.pk for item in sibling_requests]
            now = timezone.now()
            if sibling_request_ids:
                FoodRequest.objects.filter(pk__in=sibling_request_ids).update(
                    status=FoodRequest.RequestStatus.CANCELLED,
                    updated_at=now,
                )
                Delivery.objects.filter(
                    food_request_id__in=sibling_request_ids,
                    status__in=[
                        Delivery.DeliveryStatus.ASSIGNED,
                        Delivery.DeliveryStatus.ACCEPTED,
                        Delivery.DeliveryStatus.PICKED_UP,
                        Delivery.DeliveryStatus.IN_TRANSIT,
                    ],
                ).update(
                    status=Delivery.DeliveryStatus.CANCELLED,
                    updated_at=now,
                )

            DeliveryLocation.objects.filter(
                delivery__food_request__food_listing_id=listing.pk
            ).update(is_sharing=False)
            RewardTransaction.objects.get_or_create(
                delivery=delivery,
                defaults={
                    "donor": delivery.food_request.food_listing.donor,
                    "points": 10,
                    "description": "Points earned for successful food donation",
                },
            )

        return Response(DeliverySerializer(delivery).data, status=status.HTTP_200_OK)

