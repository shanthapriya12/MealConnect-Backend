from django.utils import timezone
from datetime import timedelta
from django.db import IntegrityError, transaction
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
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 10)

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

    def test_request_cannot_exceed_current_servings_and_does_not_reserve(self):
        self.client.force_authenticate(user=self.receiver)

        response = self.client.post(
            "/api/orders/create/",
            {
                "food_listing": self.food.id,
                "requested_servings": 11,
                "message": "Exceeds current available servings",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(FoodRequest.objects.count(), 0)

        response = self.client.post(
            "/api/orders/create/",
            {
                "food_listing": self.food.id,
                "requested_servings": 10,
                "message": "Within current available servings",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 10)

    def test_acceptance_reserves_servings_and_rejection_does_not(self):
        first = FoodRequest.objects.create(
            food_listing=self.food, receiver=self.receiver, requested_servings=6
        )
        second_receiver = User.objects.create_user(
            username="secondreceiver", email="second@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        second = FoodRequest.objects.create(
            food_listing=self.food, receiver=second_receiver, requested_servings=5
        )
        self.client.force_authenticate(user=self.donor)

        rejected = self.client.post(
            f"/api/orders/donor-requests/{second.pk}/decision/",
            {"decision": "REJECTED"}, format="json"
        )
        self.assertEqual(rejected.status_code, status.HTTP_200_OK)
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 10)

        accepted = self.client.post(
            f"/api/orders/donor-requests/{first.pk}/decision/",
            {"decision": "ACCEPTED"}, format="json"
        )
        self.assertEqual(accepted.status_code, status.HTTP_200_OK)
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 4)

    def test_invalid_decision_type_returns_validation_error(self):
        food_request = FoodRequest.objects.create(
            food_listing=self.food,
            receiver=self.receiver,
            requested_servings=2,
        )
        self.client.force_authenticate(user=self.donor)

        response = self.client.post(
            f"/api/orders/donor-requests/{food_request.pk}/decision/",
            {"decision": None},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_acceptance_cannot_oversell_and_cancellation_restores_once(self):
        first = FoodRequest.objects.create(
            food_listing=self.food, receiver=self.receiver, requested_servings=7
        )
        second_receiver = User.objects.create_user(
            username="thirdreceiver", email="third@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        second = FoodRequest.objects.create(
            food_listing=self.food, receiver=second_receiver, requested_servings=5
        )
        self.client.force_authenticate(user=self.donor)

        response = self.client.post(
            f"/api/orders/donor-requests/{first.pk}/decision/",
            {"decision": "ACCEPTED"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 3)

        response = self.client.post(
            f"/api/orders/donor-requests/{second.pk}/decision/",
            {"decision": "ACCEPTED"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 3)

        self.client.force_authenticate(user=self.receiver)
        response = self.client.post(f"/api/orders/my-requests/{first.pk}/cancel/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 10)

        response = self.client.post(f"/api/orders/my-requests/{first.pk}/cancel/")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.food.refresh_from_db()
        self.assertEqual(self.food.servings, 10)

    def test_receiver_cannot_request_their_own_listing(self):
        self.food.donor = self.receiver
        self.food.save(update_fields=["donor"])
        self.client.force_authenticate(user=self.receiver)

        response = self.client.post(
            "/api/orders/create/",
            {"food_listing": self.food.pk, "requested_servings": 1},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(FoodRequest.objects.count(), 0)

    def test_duplicate_active_request_is_rejected(self):
        self.client.force_authenticate(user=self.receiver)
        payload = {"food_listing": self.food.pk, "requested_servings": 2}

        first = self.client.post("/api/orders/create/", payload, format="json")
        duplicate = self.client.post("/api/orders/create/", payload, format="json")

        self.assertEqual(first.status_code, status.HTTP_201_CREATED)
        self.assertEqual(duplicate.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(FoodRequest.objects.count(), 1)

    def test_database_constraint_blocks_duplicate_active_requests(self):
        FoodRequest.objects.create(
            food_listing=self.food,
            receiver=self.receiver,
            requested_servings=2,
            status=FoodRequest.RequestStatus.ACCEPTED,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FoodRequest.objects.create(
                    food_listing=self.food,
                    receiver=self.receiver,
                    requested_servings=1,
                    status=FoodRequest.RequestStatus.PENDING,
                )

    def test_receiver_can_request_again_after_previous_request_is_cancelled(self):
        FoodRequest.objects.create(
            food_listing=self.food,
            receiver=self.receiver,
            requested_servings=2,
            status=FoodRequest.RequestStatus.CANCELLED,
        )
        self.client.force_authenticate(user=self.receiver)

        response = self.client.post(
            "/api/orders/create/",
            {"food_listing": self.food.pk, "requested_servings": 2},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(FoodRequest.objects.count(), 2)
