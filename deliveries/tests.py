
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from food.models import FoodListing
from orders.models import FoodRequest
from deliveries.models import Delivery


class DeliveryAPITests(APITestCase):

    def setUp(self):
        self.donor = User.objects.create_user(
            username="deliverydonor",
            email="deliverydonor@example.com",
            password="TestPass123!",
            role="DONOR"
        )

        self.receiver = User.objects.create_user(
            username="deliveryreceiver",
            email="deliveryreceiver@example.com",
            password="TestPass123!",
            role="RECEIVER"
        )

        self.volunteer = User.objects.create_user(
            username="deliveryvolunteer",
            email="deliveryvolunteer@example.com",
            password="TestPass123!",
            role="VOLUNTEER"
        )

        now = timezone.now()

        food = FoodListing.objects.create(
            donor=self.donor,
            food_name="Delivery Test Food",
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
            message="Delivery test",
            status="ACCEPTED"
        )

        self.delivery = Delivery.objects.create(
            food_request=food_request,
            volunteer=self.volunteer
        )

    def test_volunteer_can_view_assigned_deliveries(self):
        self.client.force_authenticate(user=self.volunteer)

        response = self.client.get("/api/deliveries/my-deliveries/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_receiver_cannot_view_volunteer_deliveries(self):
        self.client.force_authenticate(user=self.receiver)

        response = self.client.get("/api/deliveries/my-deliveries/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
