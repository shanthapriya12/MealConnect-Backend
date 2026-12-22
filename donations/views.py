
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
import io
import qrcode
from django.db.models import Sum, Count, Q
from django.conf import settings
from django.http import HttpResponse
from .models import Donation
from .serializers import DonationSerializer
from rest_framework.views import APIView
from accounts.permissions import IsMealConnectAdmin


class IsDonor(permissions.BasePermission):
    message = "A DONOR account is required."

    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and (
                request.user.role == "DONOR"
            )
        )


class DonationCreateView(generics.CreateAPIView):
    serializer_class = DonationSerializer
    permission_classes = [IsDonor]

    def perform_create(self, serializer):
        serializer.save(donor=self.request.user)


class MyDonationsView(generics.ListAPIView):
    serializer_class = DonationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Donation.objects.filter(
            donor=self.request.user
        ).order_by("-created_at")


class AdminDonationsView(generics.ListAPIView):
    serializer_class = DonationSerializer
    permission_classes = [IsMealConnectAdmin]

    def get_queryset(self):
        return Donation.objects.select_related("donor").order_by("-created_at")


class DonationVerificationView(generics.UpdateAPIView):
    serializer_class = DonationSerializer
    permission_classes = [IsMealConnectAdmin]
    queryset = Donation.objects.all()
    http_method_names = ["patch"]

    def partial_update(self, request, *args, **kwargs):
        new_status = request.data.get("status")

        if new_status not in ["VERIFIED", "REJECTED"]:
            raise ValidationError(
                {"status": "Choose VERIFIED or REJECTED."}
            )

        from django.db import transaction
        with transaction.atomic():
            donation = Donation.objects.select_for_update().get(pk=self.kwargs["pk"])
            if donation.status != "PENDING":
                return Response(
                    {"message": "This donation has already been processed."},
                    status=status.HTTP_400_BAD_REQUEST
                )
            donation.status = new_status
            if new_status == "VERIFIED":
                donation.verified_by = request.user
                donation.verified_at = timezone.now()
            donation.save(update_fields=["status", "verified_by", "verified_at"])

        return Response(
            self.get_serializer(donation).data,
            status=status.HTTP_200_OK
        )

DEMO_ORGANISATION_QR_PAYLOAD = "MEALCONNECT_DEMO_ORGANISATION_INFO_ONLY_V1"


class DonationQRCodeView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        qr = qrcode.make(DEMO_ORGANISATION_QR_PAYLOAD)

        image_buffer = io.BytesIO()
        qr.save(image_buffer, format="PNG")
        image_buffer.seek(0)

        return HttpResponse(
            image_buffer.getvalue(),
            content_type="image/png"
        )

class DummyQRScanView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        if request.data.get("payload") != DEMO_ORGANISATION_QR_PAYLOAD:
            return Response({
                "success": False,
                "demo": True,
                "message": "Invalid demo organisation QR code.",
            }, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            "success": True,
            "demo": True,
            "message": "Demo Scan Successful. No payment was made or verified.",
            "scan_result": {
                "organisation": "MealConnect",
                "purpose": "Demonstration only",
                "payment_status": "NOT PAID",
                "verification_status": "NOT VERIFIED",
            }
        }, status=status.HTTP_200_OK)
class DonationSummaryView(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        donations = Donation.objects.filter(donor=request.user)

        summary = donations.aggregate(
            total_donations=Count("id"),
            verified_count=Count(
                "id",
                filter=Q(status="VERIFIED")
            ),
            pending_count=Count(
                "id",
                filter=Q(status="PENDING")
            ),
            rejected_count=Count(
                "id",
                filter=Q(status="REJECTED")
            ),
            total_amount=Sum("amount"),
            verified_amount=Sum(
                "amount",
                filter=Q(status="VERIFIED")
            )
        )

        return Response({
            "total_donations": summary["total_donations"],
            "verified_count": summary["verified_count"],
            "pending_count": summary["pending_count"],
            "rejected_count": summary["rejected_count"],
            "total_amount": summary["total_amount"] or 0,
            "verified_amount": summary["verified_amount"] or 0
        }, status=status.HTTP_200_OK)
