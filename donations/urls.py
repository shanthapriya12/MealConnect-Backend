
from django.urls import path
from .views import (
    DonationCreateView,
    MyDonationsView,
    DonationVerificationView,
    DonationQRCodeView,
    DummyQRScanView,
    DonationSummaryView,
    AdminDonationsView,
)

urlpatterns = [
    path("create/", DonationCreateView.as_view(), name="donation-create"),
    path("my-donations/", MyDonationsView.as_view(), name="my-donations"),
    path("admin/", AdminDonationsView.as_view(), name="admin-donations"),
    path("verify/<int:pk>/", DonationVerificationView.as_view(), name="donation-verify"),
    path("qr-code/", DonationQRCodeView.as_view(), name="donation-qr-code"),
    path("scan-demo/", DummyQRScanView.as_view(), name="dummy-qr-scan"),
    path("summary/", DonationSummaryView.as_view(), name="donation-summary"),
]
