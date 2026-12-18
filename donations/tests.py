
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from donations.models import Donation
from donations.views import DEMO_ORGANISATION_QR_PAYLOAD


class DonationAPITests(APITestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="donationtestdonor",
            email="donationtest@example.com",
            password="TestPass123!",
            role="DONOR"
        )

        self.receiver = User.objects.create_user(
            username="donationtestreceiver",
            email="donationreceiver@example.com",
            password="TestPass123!",
            role="RECEIVER"
        )

    def test_donor_can_create_donation(self):
        self.client.force_authenticate(user=self.donor)

        response = self.client.post(
            "/api/donations/create/",
            {
                "amount": "250.00",
                "transaction_reference": "TEST-DONATION-001"
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Donation.objects.count(), 1)

    def test_receiver_cannot_create_donation(self):
        self.client.force_authenticate(user=self.receiver)

        response = self.client.post(
            "/api/donations/create/",
            {
                "amount": "250.00",
                "transaction_reference": "TEST-DONATION-002"
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Donation.objects.count(), 0)

    def test_only_staff_can_list_and_verify_donation_records(self):
        donation = Donation.objects.create(
            donor=self.donor,
            amount="250.00",
            transaction_reference="TEST-VERIFY-001",
        )
        self.client.force_authenticate(user=self.donor)
        self.assertEqual(
            self.client.get("/api/donations/admin/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

        admin = User.objects.create_superuser(
            username="donationadmin",
            email="donationadmin@example.com",
            password="TestPass123!",
        )
        self.client.force_authenticate(user=admin)
        self.assertEqual(self.client.get("/api/donations/admin/").status_code, status.HTTP_200_OK)

        response = self.client.patch(
            f"/api/donations/verify/{donation.pk}/",
            {"status": "VERIFIED"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        donation.refresh_from_db()
        self.assertEqual(donation.status, Donation.DonationStatus.VERIFIED)
        self.assertEqual(donation.verified_by, admin)

        duplicate = self.client.patch(
            f"/api/donations/verify/{donation.pk}/",
            {"status": "VERIFIED"},
            format="json",
        )
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)

    def test_organisation_qr_is_a_non_payment_demo_png(self):
        response = self.client.get("/api/donations/qr-code/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "image/png")

    def test_demo_qr_scan_accepts_only_demo_payload_and_does_not_verify_donations(self):
        donation = Donation.objects.create(donor=self.donor, amount="25.00")
        self.client.force_authenticate(user=self.donor)

        success = self.client.post(
            "/api/donations/scan-demo/",
            {"payload": DEMO_ORGANISATION_QR_PAYLOAD},
            format="json",
        )
        self.assertEqual(success.status_code, status.HTTP_200_OK)
        self.assertTrue(success.data["demo"])
        self.assertEqual(success.data["scan_result"]["payment_status"], "NOT PAID")
        self.assertEqual(success.data["scan_result"]["verification_status"], "NOT VERIFIED")

        invalid = self.client.post(
            "/api/donations/scan-demo/", {"payload": "upi://pay?pa=someone"}, format="json"
        )
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)
        donation.refresh_from_db()
        self.assertEqual(donation.status, Donation.DonationStatus.PENDING)
