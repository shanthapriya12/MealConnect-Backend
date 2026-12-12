from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from food.models import FoodListing
from orders.models import FoodRequest


class OrderAPITests(APITestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="orderdonor",
            email="orderdonor@example.com",
            password="TestPass123!",
            role="DONOR"
        )

        self.receiver = User.objects.create_user(
            username="orderreceiver",
            email="orderreceiver@example.com",
            password="TestPass123!",
            role="RECEIVER"
        )

        now = timezone.now()

        self.food = FoodListing.objects.create(
            donor=self.donor,
            food_name="Test Meals",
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
            pincode="638001"
        )

    def test_receiver_can_create_food_request(self):
        self.client.force_authenticate(user=self.receiver)

        response = self.client.post(
            "/api/orders/create/",
            {
                "food_listing": self.food.id,
                "requested_servings": 3,
                "message": "Food request test"
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(FoodRequest.objects.count(), 1)

    def test_donor_cannot_create_food_request(self):
        self.client.force_authenticate(user=self.donor)

        response = self.client.post(
            "/api/orders/create/",
            {
                "food_listing": self.food.id,
                "requested_servings": 3,
                "message": "Invalid donor request"
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(FoodRequest.objects.count(), 0)
