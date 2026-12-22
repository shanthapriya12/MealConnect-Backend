
from django.db import transaction
from django.db.utils import IntegrityError
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from food.models import FoodListing
from .models import FoodRequest
from .serializers import FoodRequestSerializer
from accounts.permissions import IsMealConnectAdmin


class IsReceiver(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.user.role == "RECEIVER" or IsMealConnectAdmin().has_permission(request, view))


class IsDonor(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (request.user.role == "DONOR" or IsMealConnectAdmin().has_permission(request, view))


class FoodRequestCreateView(generics.CreateAPIView):
    serializer_class = FoodRequestSerializer
    permission_classes = [permissions.IsAuthenticated, IsReceiver]

    def perform_create(self, serializer):
        if IsMealConnectAdmin().has_permission(self.request, self):
            raise PermissionDenied("Administrators manage requests through the admin request tools.")
        food_listing = serializer.validated_data["food_listing"]

        if food_listing.donor_id == self.request.user.id:
            raise PermissionDenied("You cannot request your own food listing.")

        try:
            with transaction.atomic():
                listing = FoodListing.objects.select_for_update().get(
                    pk=food_listing.pk
                )

                if listing.status != "AVAILABLE" or listing.expiry_time <= timezone.now():
                    raise PermissionDenied("This food is no longer available.")

                requested_servings = serializer.validated_data["requested_servings"]
                if requested_servings > listing.servings:
                    raise ValidationError({
                        "requested_servings": "Requested servings exceed available servings."
                    })

                active_request_exists = FoodRequest.objects.filter(
                    food_listing=listing,
                    receiver=self.request.user,
                    status__in=[
                        FoodRequest.RequestStatus.PENDING,
                        FoodRequest.RequestStatus.ACCEPTED,
                    ],
                ).exists()
                if active_request_exists:
                    raise ValidationError({
                        "detail": "You already have an active request for this food listing."
                    })

                serializer.save(receiver=self.request.user)
        except IntegrityError as error:
            # The conditional unique constraint is the final guard when
            # simultaneous requests pass the application-level check.
            raise ValidationError({
                "detail": "You already have an active request for this food listing."
            }) from error


class MyFoodRequestsView(generics.ListAPIView):
    serializer_class = FoodRequestSerializer
    permission_classes = [permissions.IsAuthenticated, IsReceiver]

    def get_queryset(self):
        if IsMealConnectAdmin().has_permission(self.request, self):
            return FoodRequest.objects.select_related("receiver", "food_listing").all().order_by("-created_at")
        return (
            FoodRequest.objects
            .select_related("receiver", "food_listing")
            .filter(receiver=self.request.user)
            .order_by("-created_at")
        )


class DonorFoodRequestsView(generics.ListAPIView):
    serializer_class = FoodRequestSerializer
    permission_classes = [permissions.IsAuthenticated, IsDonor]

    def get_queryset(self):
        if IsMealConnectAdmin().has_permission(self.request, self):
            return FoodRequest.objects.select_related("receiver", "food_listing").all().order_by("-created_at")
        return (
            FoodRequest.objects
            .select_related("receiver", "food_listing")
            .filter(food_listing__donor=self.request.user)
            .order_by("-created_at")
        )



class DonorRequestDecisionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsDonor]

    def post(self, request, pk):
        raw_decision = request.data.get("decision", "")
        if not isinstance(raw_decision, str):
            raise ValidationError({"decision": "Choose ACCEPTED or REJECTED."})
        decision = raw_decision.strip().upper()

        if decision not in ["ACCEPTED", "REJECTED"]:
            raise ValidationError({
                "decision": "Choose ACCEPTED or REJECTED."
            })

        with transaction.atomic():
            try:
                lookup = {"pk": pk}
                if not IsMealConnectAdmin().has_permission(request, self):
                    lookup["food_listing__donor"] = request.user
                listing_id = FoodRequest.objects.only("food_listing_id").get(**lookup).food_listing_id
            except FoodRequest.DoesNotExist:
                return Response(
                    {"detail": "Request not found."},
                    status=status.HTTP_404_NOT_FOUND
                )

            listing = FoodListing.objects.select_for_update().get(pk=listing_id)
            try:
                lookup = {"pk": pk, "food_listing_id": listing.pk}
                if not IsMealConnectAdmin().has_permission(request, self):
                    lookup["food_listing__donor"] = request.user
                food_request = FoodRequest.objects.select_for_update().get(**lookup)
            except FoodRequest.DoesNotExist:
                return Response(
                    {"detail": "Request not found."},
                    status=status.HTTP_404_NOT_FOUND
                )

            if food_request.status != "PENDING":
                raise ValidationError({
                    "detail": "This request has already been processed."
                })

            if decision == "ACCEPTED":
                if listing.status != "AVAILABLE":
                    raise ValidationError({
                        "detail": "This food is no longer available."
                    })

                if listing.expiry_time <= timezone.now():
                    raise ValidationError({
                        "detail": "This food listing has expired."
                    })

                if food_request.requested_servings > listing.servings:
                    raise ValidationError({
                        "detail": "Not enough servings are available."
                    })

                listing.servings = (
                    listing.servings - food_request.requested_servings
                )

                if listing.servings == 0:
                    listing.status = "RESERVED"

                listing.save()

            food_request.status = decision
            food_request.save()

            food_request.refresh_from_db()

        return Response(FoodRequestSerializer(food_request).data)


class ReceiverRequestCancellationView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsReceiver]

    def post(self, request, pk):
        if IsMealConnectAdmin().has_permission(request, self):
            raise PermissionDenied("Administrators cannot cancel a request as its receiver.")
        with transaction.atomic():
            try:
                listing_id = FoodRequest.objects.only("food_listing_id").get(
                    pk=pk,
                    receiver=request.user,
                ).food_listing_id
            except FoodRequest.DoesNotExist:
                return Response(
                    {"detail": "Request not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            listing = FoodListing.objects.select_for_update().get(pk=listing_id)
            try:
                food_request = FoodRequest.objects.select_for_update().get(
                    pk=pk,
                    receiver=request.user,
                    food_listing_id=listing.pk,
                )
            except FoodRequest.DoesNotExist:
                return Response(
                    {"detail": "Request not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )

            if food_request.status not in [
                FoodRequest.RequestStatus.PENDING,
                FoodRequest.RequestStatus.ACCEPTED,
            ]:
                raise ValidationError({"detail": "This request cannot be cancelled."})

            if food_request.status == FoodRequest.RequestStatus.ACCEPTED:
                # A volunteer cancellation alone does not release servings.
                # The receiver may then cancel the request to restore them.
                delivery = getattr(food_request, "delivery", None)
                if delivery and delivery.status != "CANCELLED":
                    raise ValidationError({
                        "detail": "Cancel the delivery assignment before cancelling this request."
                    })

                listing.servings += food_request.requested_servings
                if listing.status == FoodListing.FoodStatus.RESERVED:
                    listing.status = FoodListing.FoodStatus.AVAILABLE
                listing.save(update_fields=["servings", "status", "updated_at"])

            food_request.status = FoodRequest.RequestStatus.CANCELLED
            food_request.save(update_fields=["status", "updated_at"])

        return Response(FoodRequestSerializer(food_request).data)
