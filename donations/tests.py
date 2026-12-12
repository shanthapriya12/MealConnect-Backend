
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from donations.models import Donation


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
