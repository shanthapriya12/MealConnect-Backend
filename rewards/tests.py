
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from food.models import FoodListing
from orders.models import FoodRequest
from deliveries.models import Delivery
from rewards.models import RewardTransaction


class RewardAPITests(APITestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="rewarddonor",
            email="rewarddonor@example.com",
            password="TestPass123!",
            role="DONOR"
        )

        self.receiver = User.objects.create_user(
            username="rewardreceiver",
            email="rewardreceiver@example.com",
            password="TestPass123!",
            role="RECEIVER"
        )

        self.volunteer = User.objects.create_user(
            username="rewardvolunteer",
            email="rewardvolunteer@example.com",
            password="TestPass123!",
            role="VOLUNTEER"
        )

        now = timezone.now()

        food = FoodListing.objects.create(
            donor=self.donor,
            food_name="Reward Test Food",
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

        food_request = FoodRequest.objects.create(
            food_listing=food,
            receiver=self.receiver,
            requested_servings=2,
            message="Reward test",
            status="COMPLETED"
        )

        delivery = Delivery.objects.create(
            food_request=food_request,
            volunteer=self.volunteer,
            status="DELIVERED"
        )

        RewardTransaction.objects.create(
            donor=self.donor,
            delivery=delivery,
            points=10,
            description="Completed food delivery"
        )

    def test_donor_can_view_reward_summary(self):
        self.client.force_authenticate(user=self.donor)

        response = self.client.get("/api/rewards/summary/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_receiver_cannot_view_reward_summary(self):
        self.client.force_authenticate(user=self.receiver)

        response = self.client.get("/api/rewards/summary/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
