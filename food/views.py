
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from .models import FoodListing
from .serializers import FoodListingSerializer
from accounts.permissions import IsMealConnectAdmin


class IsDonor(permissions.BasePermission):
    message = "A DONOR account is required to publish or manage food listings."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and (request.user.role == "DONOR" or IsMealConnectAdmin().has_permission(request, view))
        )


class IsActualDonor(permissions.BasePermission):
    message = "A DONOR account is required to publish food listings."

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "DONOR"


class FoodListCreateView(generics.ListCreateAPIView):

    serializer_class = FoodListingSerializer
    search_fields = ["food_name", "description", "city"]

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsActualDonor()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        queryset = FoodListing.objects.select_related("donor").filter(
            status=FoodListing.FoodStatus.AVAILABLE,
            expiry_time__gt=timezone.now()
        )
        if IsMealConnectAdmin().has_permission(self.request, self):
            queryset = FoodListing.objects.select_related("donor").all()

        city = self.request.query_params.get("city")

        if city:
            queryset = queryset.filter(city__iexact=city)

        category = self.request.query_params.get("category")

        if category:
            queryset = queryset.filter(category=category.upper())

        return queryset.order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(donor=self.request.user)


class MyFoodListingsView(generics.ListAPIView):
    serializer_class = FoodListingSerializer
    permission_classes = [permissions.IsAuthenticated, IsDonor]

    def get_queryset(self):
        if IsMealConnectAdmin().has_permission(self.request, self):
            return FoodListing.objects.select_related("donor").all().order_by("-created_at")
        return (
            FoodListing.objects.select_related("donor")
            .filter(donor=self.request.user)
            .order_by("-created_at")
        )


class FoodDetailView(generics.RetrieveUpdateDestroyAPIView):

    serializer_class = FoodListingSerializer

    def get_queryset(self):
        if IsMealConnectAdmin().has_permission(self.request, self):
            return FoodListing.objects.select_related("donor").all()
        return FoodListing.objects.select_related("donor").filter(
            expiry_time__gt=timezone.now()
        )

    def get_permissions(self):
        if self.request.method in ["PUT", "PATCH", "DELETE"]:
            return [permissions.IsAuthenticated(), IsDonor()]
        return [permissions.IsAuthenticated()]

    def perform_update(self, serializer):
        is_admin = IsMealConnectAdmin().has_permission(self.request, self)
        if serializer.instance.donor != self.request.user and not is_admin:
            raise PermissionDenied(
                "You can only update your own food listings."
            )

        if serializer.instance.status == FoodListing.FoodStatus.COLLECTED:
            raise ValidationError("Collected food listings cannot be updated.")

        serializer.save()

    def perform_destroy(self, instance):
        is_admin = IsMealConnectAdmin().has_permission(self.request, self)
        if instance.donor != self.request.user and not is_admin:
            raise PermissionDenied(
                "You can only delete your own food listings."
            )

        if instance.status == FoodListing.FoodStatus.COLLECTED:
            raise ValidationError("Collected food listings cannot be deleted.")

        instance.delete()
