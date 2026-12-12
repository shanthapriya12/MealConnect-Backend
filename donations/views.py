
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


class IsDonor(permissions.BasePermission):
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated
            and request.user.role == "DONOR"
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


class DonationVerificationView(generics.UpdateAPIView):
    serializer_class = DonationSerializer
    permission_classes = [permissions.IsAdminUser]
    queryset = Donation.objects.all()
    http_method_names = ["patch"]

    def partial_update(self, request, *args, **kwargs):
        donation = self.get_object()

        if donation.status != "PENDING":
            return Response(
                {"message": "This donation has already been processed."},
                status=status.HTTP_400_BAD_REQUEST
            )

        new_status = request.data.get("status")

        if new_status not in ["VERIFIED", "REJECTED"]:
            raise ValidationError(
                {"status": "Choose VERIFIED or REJECTED."}
            )

        donation.status = new_status

        if new_status == "VERIFIED":
            donation.verified_by = request.user
            donation.verified_at = timezone.now()

        donation.save()

        return Response(
            self.get_serializer(donation).data,
            status=status.HTTP_200_OK
        )

class DonationQRCodeView(generics.GenericAPIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        upi_id = settings.ORGANISATION_UPI_ID
        upi_name = settings.ORGANISATION_UPI_NAME

        if not upi_id:
            return Response(
                {"message": "Organisation UPI ID has not been configured yet."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        upi_link = (
            f"upi://pay?pa={upi_id}"
            f"&pn={upi_name}"
            f"&cu=INR"
        )

        qr = qrcode.make(upi_link)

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
        return Response({
            "success": True,
            "demo": True,
            "message": "Demo QR scan completed successfully.",
            "scan_result": {
                "type": "DEMO",
                "reference": "MEALCONNECT-DEMO-001",
                "status": "DEMO_ONLY"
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