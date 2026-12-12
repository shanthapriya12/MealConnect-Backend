
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from django.utils import timezone

from .models import FoodListing
from .serializers import FoodListingSerializer


class IsDonor(permissions.BasePermission):

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == "DONOR"
        )


class FoodListCreateView(generics.ListCreateAPIView):

    serializer_class = FoodListingSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [permissions.IsAuthenticated(), IsDonor()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        queryset = FoodListing.objects.select_related("donor").filter(
            status=FoodListing.FoodStatus.AVAILABLE,
            expiry_time__gt=timezone.now()
        )

        city = self.request.query_params.get("city")

        if city:
            queryset = queryset.filter(city__iexact=city)

        category = self.request.query_params.get("category")

        if category:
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
            raise PermissionDenied(
                "You can only update your own food listings."
            )

        serializer.save()

    def perform_destroy(self, instance):
        if instance.donor != self.request.user:
            raise PermissionDenied(
                "You can only delete your own food listings."
            )

        instance.delete()
