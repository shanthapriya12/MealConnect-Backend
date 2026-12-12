
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from food.models import FoodListing
from orders.models import FoodRequest
from deliveries.models import Delivery
from reviews.models import Review


class ReviewAPITests(APITestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="reviewdonor",
            email="reviewdonor@example.com",
            password="TestPass123!",
            role="DONOR"
        )

        self.receiver = User.objects.create_user(
            username="reviewreceiver",
            email="reviewreceiver@example.com",
            password="TestPass123!",
            role="RECEIVER"
        )

        self.volunteer = User.objects.create_user(
            username="reviewvolunteer",
            email="reviewvolunteer@example.com",
            password="TestPass123!",
            role="VOLUNTEER"
        )

        now = timezone.now()

        food = FoodListing.objects.create(
            donor=self.donor,
            food_name="Review Test Food",
            description="Fresh food",
            category="COOKED",
            quantity=5,
            quantity_unit="kg",
            servings=5,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=5),
            pickup_address="Test Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001"
        )

        self.food_request = FoodRequest.objects.create(
            food_listing=food,
            receiver=self.receiver,
            requested_servings=2,
            message="Review test",
            status="COMPLETED"
        )

        Delivery.objects.create(
            food_request=self.food_request,
            volunteer=self.volunteer,
            status="DELIVERED"
        )

    def test_receiver_can_submit_review(self):
        self.client.force_authenticate(user=self.receiver)

        response = self.client.post(
            "/api/reviews/create/",
            {
                "food_request": self.food_request.id,
                "rating": 5,
                "comment": "Excellent food and delivery."
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Review.objects.count(), 1)

    def test_donor_cannot_submit_review(self):
        self.client.force_authenticate(user=self.donor)

        response = self.client.post(
            "/api/reviews/create/",
            {
                "food_request": self.food_request.id,
                "rating": 5,
                "comment": "Test review."
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(Review.objects.count(), 0)
