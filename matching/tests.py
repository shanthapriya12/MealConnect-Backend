from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from food.models import FoodListing


class MatchingAPITests(APITestCase):

    def setUp(self):
        self.receiver = User.objects.create_user(
            username="matchreceiver",
            email="matchreceiver@example.com",
            password="TestPass123!",
            role="RECEIVER",
            latitude=11.341000,
            longitude=77.717200
        )

        self.donor = User.objects.create_user(
            username="matchdonor",
            email="matchdonor@example.com",
            password="TestPass123!",
            role="DONOR"
        )

        now = timezone.now()

        FoodListing.objects.create(
            donor=self.donor,
            food_name="Matching Test Meals",
            description="Fresh food",
            category="COOKED",
            quantity=5,
            quantity_unit="kg",
            servings=10,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=5),
            pickup_address="Test Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
            latitude=11.340000,
            longitude=77.710000
        )

    def test_receiver_can_get_food_matches(self):
        self.client.force_authenticate(user=self.receiver)

        response = self.client.get("/api/matching/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(response.data), 1)

    def test_donor_cannot_access_food_matches(self):
        self.client.force_authenticate(user=self.donor)

        response = self.client.get("/api/matching/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)