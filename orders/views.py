
from django.db import transaction
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from food.models import FoodListing
from .models import FoodRequest
from .serializers import FoodRequestSerializer


class IsReceiver(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "RECEIVER"


class IsDonor(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "DONOR"


class FoodRequestCreateView(generics.CreateAPIView):
    serializer_class = FoodRequestSerializer
    permission_classes = [permissions.IsAuthenticated, IsReceiver]

    def perform_create(self, serializer):
        food_listing = serializer.validated_data["food_listing"]

        if food_listing.donor_id == self.request.user.id:
            raise PermissionDenied("You cannot request your own food listing.")

        with transaction.atomic():
            listing = FoodListing.objects.select_for_update().get(
                pk=food_listing.pk
            )

            if listing.status != "AVAILABLE" or listing.expiry_time <= timezone.now():
                raise PermissionDenied("This food is no longer available.")

            requested_servings = serializer.validated_data["requested_servings"]

            if requested_servings > listing.servings:
                raise PermissionDenied("Requested servings exceed available servings.")

            serializer.save(receiver=self.request.user)


class MyFoodRequestsView(generics.ListAPIView):
    serializer_class = FoodRequestSerializer
    permission_classes = [permissions.IsAuthenticated, IsReceiver]

    def get_queryset(self):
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
        return (
            FoodRequest.objects
            .select_related("receiver", "food_listing")
            .filter(food_listing__donor=self.request.user)
            .order_by("-created_at")
        )



class DonorRequestDecisionView(APIView):
    permission_classes = [permissions.IsAuthenticated, IsDonor]

    def post(self, request, pk):
        decision = request.data.get("decision", "").upper()

        if decision not in ["ACCEPTED", "REJECTED"]:
            raise ValidationError({
                "decision": "Choose ACCEPTED or REJECTED."
            })

        with transaction.atomic():
            try:
                food_request = FoodRequest.objects.select_for_update().get(
                    pk=pk,
                    food_listing__donor=request.user
                )
            except FoodRequest.DoesNotExist:
                return Response(
                    {"detail": "Request not found."},
                    status=status.HTTP_404_NOT_FOUND
                )

            if food_request.status != "PENDING":
                raise ValidationError({
                    "detail": "This request has already been processed."
                })

            listing = FoodListing.objects.select_for_update().get(
                pk=food_request.food_listing_id
            )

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
