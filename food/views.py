from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from django.utils import timezone

from .models import FoodListing
from .serializers import FoodListingSerializer


class IsDonor(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == "DONOR"


class FoodListCreateView(generics.ListCreateAPIView):
    serializer_class = FoodListingSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsDonor()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        queryset = FoodListing.objects.select_related("donor")

        # Donors need to see their own complete history, including reserved,
        # collected and expired listings. Public browsing stays AVAILABLE-only.
        if (
            self.request.query_params.get("mine") == "1"
            and self.request.user.is_authenticated
            and self.request.user.role == "DONOR"
        ):
            queryset = queryset.filter(donor=self.request.user)
        else:
            queryset = queryset.filter(
                status=FoodListing.FoodStatus.AVAILABLE,
                expiry_time__gt=timezone.now()
            )

        city = self.request.query_params.get("city")
        if city and self.request.query_params.get("mine") != "1":
            queryset = queryset.filter(city__iexact=city)

        category = self.request.query_params.get("category")
        if category and self.request.query_params.get("mine") != "1":
            queryset = queryset.filter(category=category.upper())

        return queryset.order_by("-created_at")

    def perform_create(self, serializer):
        serializer.save(donor=self.request.user)


class FoodDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = FoodListingSerializer

    def get_queryset(self):
        return FoodListing.objects.select_related("donor").filter(
            expiry_time__gt=timezone.now()
        )

    def get_permissions(self):
        if self.request.method in ["PUT", "PATCH", "DELETE"]:
            return [permissions.IsAuthenticated(), IsDonor()]
        return [permissions.IsAuthenticated()]

    def perform_update(self, serializer):
        if serializer.instance.donor != self.request.user:
            raise PermissionDenied("You can only update your own food listings.")
        if serializer.instance.status == FoodListing.FoodStatus.COLLECTED:
            raise PermissionDenied("Delivered food listings cannot be changed.")
        serializer.save()

    def perform_destroy(self, instance):
        if instance.donor != self.request.user:
            raise PermissionDenied("You can only delete your own food listings.")
        if instance.status == FoodListing.FoodStatus.COLLECTED:
            raise PermissionDenied("Delivered food listings cannot be deleted.")
        instance.delete()
