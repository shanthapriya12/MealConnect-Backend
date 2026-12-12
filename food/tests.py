from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from accounts.models import User
from food.models import FoodListing
from django.utils import timezone
from datetime import timedelta


class FoodAPITests(APITestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="foodtestdonor",
            email="foodtest@example.com",
            password="TestPass123!",
            role="DONOR"
        )

        self.client.force_authenticate(user=self.donor)

    def test_donor_can_view_food_listings(self):
        response = self.client.get("/api/food/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_donor_can_create_food_listing(self):
        now = timezone.now()

        data = {
            "food_name": "Test Vegetable Rice",
            "description": "Freshly prepared rice",
            "category": "COOKED",
            "quantity": "5",
            "quantity_unit": "kg",
            "servings": 10,
            "prepared_at": (now - timedelta(hours=1)).isoformat(),
            "expiry_time": (now + timedelta(hours=5)).isoformat(),
            "pickup_address": "Test Address",
            "city": "Erode",
            "state": "Tamil Nadu",
            "pincode": "638001"
        }

        response = self.client.post(
            "/api/food/",
            data,
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(FoodListing.objects.count(), 1)