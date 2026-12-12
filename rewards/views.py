
from django.db.models import Sum
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from .models import RewardTransaction
from .serializers import RewardTransactionSerializer


class DonorRewardHistoryView(generics.ListAPIView):
    serializer_class = RewardTransactionSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if self.request.user.role != "DONOR":
            raise PermissionDenied(
                "Only donors can view reward history."
            )

        return (
            RewardTransaction.objects
            .filter(donor=self.request.user)
            .select_related(
                "donor",
                "delivery__food_request__food_listing"
            )
            .order_by("-created_at")
        )


class DonorRewardSummaryView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        if request.user.role != "DONOR":
            raise PermissionDenied(
                "Only donors can view reward points."
            )

        total_points = (
            RewardTransaction.objects
            .filter(donor=request.user)
            .aggregate(total=Sum("points"))["total"]
            or 0
        )

        return Response({
            "donor": request.user.username,
            "total_points": total_points,
            "certificate_eligible": total_points >= 100
        })
