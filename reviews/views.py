
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError, PermissionDenied

from .models import Review
from .serializers import ReviewSerializer


class ReviewCreateView(generics.CreateAPIView):
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        user = self.request.user

        if user.role != "RECEIVER":
            raise PermissionDenied(
                "Only receivers can submit reviews."
            )

        food_request = serializer.validated_data["food_request"]

        if food_request.receiver != user:
            raise PermissionDenied(
                "You can review only your own food requests."
            )

        if food_request.status != "COMPLETED":
            raise ValidationError(
                "You can review only completed food requests."
            )

        if not hasattr(food_request, "delivery"):
            raise ValidationError(
                "A completed delivery is required before reviewing."
            )

        if food_request.delivery.status != "DELIVERED":
            raise ValidationError(
                "You can review only successfully delivered food."
            )

        if Review.objects.filter(food_request=food_request).exists():
            raise ValidationError(
                "You have already reviewed this food request."
            )

        serializer.save(
            receiver=user,
            donor=food_request.food_listing.donor
        )


class DonorReviewListView(generics.ListAPIView):
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != "DONOR":
            raise PermissionDenied(
                "Only donors can view their reviews."
            )

        return (
            Review.objects
            .filter(donor=self.request.user)
            .select_related(
                "donor",
                "receiver",
                "food_request__food_listing"
            )
            .order_by("-created_at")
        )
