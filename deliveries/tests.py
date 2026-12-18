
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework import status

from accounts.models import User
from food.models import FoodListing
from orders.models import FoodRequest
from deliveries.models import Delivery
from deliveries.models import DeliveryLocation
from rewards.models import RewardTransaction
from deliveries.views import make_delivery_confirmation_token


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

    def test_assigned_volunteer_can_accept_pick_up_and_start_transit(self):
        self.client.force_authenticate(user=self.volunteer)
        transitions = ["ACCEPTED", "PICKED_UP", "IN_TRANSIT"]

        for next_status in transitions:
            response = self.client.post(
                f"/api/deliveries/{self.delivery.pk}/update-status/",
                {"status": next_status},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_200_OK)
            self.assertEqual(response.data["status"], next_status)

    def test_receiver_can_list_only_deliveries_for_own_requests(self):
        other_receiver = User.objects.create_user(
            username="listotherreceiver", email="listother@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        other_request = FoodRequest.objects.create(
            food_listing=self.delivery.food_request.food_listing,
            receiver=other_receiver,
            requested_servings=1,
            status=FoodRequest.RequestStatus.ACCEPTED,
        )
        other_delivery = Delivery.objects.create(
            food_request=other_request, volunteer=self.volunteer
        )
        self.client.force_authenticate(user=self.receiver)
        response = self.client.get("/api/deliveries/my-deliveries/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        delivery_ids = [item["id"] for item in response.data["results"]]
        self.assertEqual(delivery_ids, [self.delivery.pk])
        self.assertNotIn(other_delivery.pk, delivery_ids)

    def test_receiver_can_access_own_delivery_details(self):
        self.volunteer.phone = "9876543210"
        self.volunteer.save(update_fields=["phone"])
        self.client.force_authenticate(user=self.receiver)

        response = self.client.get(f"/api/deliveries/{self.delivery.pk}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["id"], self.delivery.pk)
        self.assertEqual(response.data["food_name"], "Delivery Test Food")
        self.assertEqual(response.data["volunteer_name"], self.volunteer.username)
        self.assertEqual(response.data["volunteer_phone"], "9876543210")
        self.assertEqual(response.data["assigned_at"], response.data["created_at"])
        self.assertEqual(response.data["request_details"]["requested_servings"], 2)
        self.assertEqual(response.data["request_details"]["pickup_address"], "Test Address")
        self.assertEqual(response.data["request_details"]["city"], "Erode")
        self.assertIsNone(response.data["live_location"])

    def test_receiver_cannot_access_another_receivers_delivery(self):
        other_receiver = User.objects.create_user(
            username="detailotherreceiver", email="detailother@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        other_request = FoodRequest.objects.create(
            food_listing=self.delivery.food_request.food_listing,
            receiver=other_receiver,
            requested_servings=1,
            status=FoodRequest.RequestStatus.ACCEPTED,
        )
        other_delivery = Delivery.objects.create(
            food_request=other_request, volunteer=self.volunteer
        )
        self.client.force_authenticate(user=self.receiver)

        response = self.client.get(f"/api/deliveries/{other_delivery.pk}/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_volunteer_list_and_detail_are_scoped_to_assignments(self):
        other_volunteer = User.objects.create_user(
            username="otherdeliveryvolunteer", email="othervolunteer@example.com",
            password="TestPass123!", role="VOLUNTEER"
        )
        other_receiver = User.objects.create_user(
            username="volunteerlistreceiver", email="volunteerlistreceiver@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        other_request = FoodRequest.objects.create(
            food_listing=self.delivery.food_request.food_listing,
            receiver=other_receiver,
            requested_servings=1,
            status=FoodRequest.RequestStatus.ACCEPTED,
        )
        other_delivery = Delivery.objects.create(
            food_request=other_request, volunteer=other_volunteer
        )
        self.client.force_authenticate(user=self.volunteer)

        listing_response = self.client.get("/api/deliveries/my-deliveries/")
        detail_response = self.client.get(f"/api/deliveries/{other_delivery.pk}/")
        location_response = self.client.post(
            f"/api/deliveries/{other_delivery.pk}/update-location/",
            {"latitude": 11.3, "longitude": 77.7},
            format="json",
        )

        self.assertEqual(listing_response.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in listing_response.data["results"]], [self.delivery.pk])
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(location_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_only_listing_donor_can_assign_delivery(self):
        other_donor = User.objects.create_user(
            username="unauthorizedassigner", email="unauthorizedassigner@example.com",
            password="TestPass123!", role="DONOR"
        )
        replacement_volunteer = User.objects.create_user(
            username="assignvolunteer", email="assignvolunteer@example.com",
            password="TestPass123!", role="VOLUNTEER"
        )
        self.client.force_authenticate(user=other_donor)

        response = self.client.post(
            "/api/deliveries/assign/",
            {
                "food_request": self.delivery.food_request_id,
                "volunteer": replacement_volunteer.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.volunteer, self.volunteer)

    def test_donor_can_assign_accepted_request_to_volunteer(self):
        another_volunteer = User.objects.create_user(
            username="newassignmentvolunteer",
            email="newassignmentvolunteer@example.com",
            password="TestPass123!",
            role="VOLUNTEER",
        )
        self.delivery.status = Delivery.DeliveryStatus.CANCELLED
        self.delivery.save(update_fields=["status"])
        self.client.force_authenticate(user=self.donor)

        response = self.client.post(
            "/api/deliveries/assign/",
            {
                "food_request": self.delivery.food_request_id,
                "volunteer": another_volunteer.pk,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["volunteer"], another_volunteer.pk)
        self.assertEqual(response.data["status"], Delivery.DeliveryStatus.ASSIGNED)

    def test_donor_list_and_detail_are_scoped_to_owned_food_listings(self):
        other_donor = User.objects.create_user(
            username="otherdeliverydonor", email="otherdonor@example.com",
            password="TestPass123!", role="DONOR"
        )
        now = timezone.now()
        other_listing = FoodListing.objects.create(
            donor=other_donor,
            food_name="Other donor food",
            description="Private donor listing",
            category="COOKED",
            quantity=2,
            quantity_unit="kg",
            servings=3,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=4),
            pickup_address="Other donor address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
        )
        other_request = FoodRequest.objects.create(
            food_listing=other_listing,
            receiver=self.receiver,
            requested_servings=1,
            status=FoodRequest.RequestStatus.ACCEPTED,
        )
        other_delivery = Delivery.objects.create(
            food_request=other_request, volunteer=self.volunteer
        )

        self.client.force_authenticate(user=self.donor)
        own_list = self.client.get("/api/deliveries/my-deliveries/")
        own_detail = self.client.get(f"/api/deliveries/{self.delivery.pk}/")
        other_detail = self.client.get(f"/api/deliveries/{other_delivery.pk}/")
        self.assertEqual(own_list.status_code, status.HTTP_200_OK)
        self.assertEqual([row["id"] for row in own_list.data["results"]], [self.delivery.pk])
        self.assertEqual(own_detail.status_code, status.HTTP_200_OK)
        self.assertEqual(other_detail.status_code, status.HTTP_404_NOT_FOUND)

    def test_location_is_visible_only_while_sharing_is_active(self):
        location = DeliveryLocation.objects.create(
            delivery=self.delivery, latitude=11.341, longitude=77.717
        )
        self.client.force_authenticate(user=self.receiver)

        active_response = self.client.get(f"/api/deliveries/{self.delivery.pk}/")
        self.assertEqual(active_response.status_code, status.HTTP_200_OK)
        self.assertEqual(active_response.data["live_location"]["latitude"], Decimal("11.341000"))

        location.is_sharing = False
        location.save(update_fields=["is_sharing"])
        stopped_response = self.client.get(f"/api/deliveries/{self.delivery.pk}/")
        self.assertEqual(stopped_response.status_code, status.HTTP_200_OK)
        self.assertIsNone(stopped_response.data["live_location"])

    def test_volunteer_location_accepts_and_persists_eight_decimal_places(self):
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])
        self.client.force_authenticate(user=self.volunteer)

        response = self.client.post(
            f"/api/deliveries/{self.delivery.pk}/update-location/",
            {"latitude": "89.12345678", "longitude": "179.12345678"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["location"]["latitude"], "89.12345678")
        self.assertEqual(response.data["location"]["longitude"], "179.12345678")
        location = DeliveryLocation.objects.get(delivery=self.delivery)
        self.assertEqual(location.latitude, Decimal("89.12345678"))
        self.assertEqual(location.longitude, Decimal("179.12345678"))

    def test_only_assigned_volunteer_can_update_delivery_location(self):
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])
        payload = {"latitude": "11.34123456", "longitude": "77.71234567"}

        self.client.force_authenticate(user=self.volunteer)
        allowed = self.client.post(
            f"/api/deliveries/{self.delivery.pk}/update-location/",
            payload,
            format="json",
        )
        self.assertEqual(allowed.status_code, status.HTTP_200_OK)

        for user in (self.donor, self.receiver):
            self.client.force_authenticate(user=user)
            denied = self.client.post(
                f"/api/deliveries/{self.delivery.pk}/update-location/",
                payload,
                format="json",
            )
            self.assertEqual(denied.status_code, status.HTTP_403_FORBIDDEN)

    def test_volunteer_location_rejects_out_of_range_coordinates(self):
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])
        self.client.force_authenticate(user=self.volunteer)

        for latitude, longitude in [("90.00000001", "0"), ("0", "180.00000001")]:
            response = self.client.post(
                f"/api/deliveries/{self.delivery.pk}/update-location/",
                {"latitude": latitude, "longitude": longitude},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(DeliveryLocation.objects.filter(delivery=self.delivery).exists())

    def test_delivery_details_return_null_location_when_none_exists(self):
        self.client.force_authenticate(user=self.receiver)
        response = self.client.get(f"/api/deliveries/{self.delivery.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["live_location"])

    def confirm(self, receiver=None, token=None):
        self.client.force_authenticate(user=receiver or self.receiver)
        return self.client.post(
            "/api/deliveries/confirm-receipt/",
            {"token": token or make_delivery_confirmation_token(self.delivery.pk)},
            format="json",
        )

    def test_receiver_qr_confirmation_completes_delivery_and_awards_once(self):
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])
        location = DeliveryLocation.objects.create(
            delivery=self.delivery, latitude=11.34, longitude=77.71
        )

        response = self.confirm()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.delivery.refresh_from_db()
        self.delivery.food_request.refresh_from_db()
        listing = self.delivery.food_request.food_listing
        listing.refresh_from_db()
        location.refresh_from_db()
        self.assertEqual(self.delivery.status, Delivery.DeliveryStatus.DELIVERED)
        self.assertEqual(self.delivery.food_request.status, FoodRequest.RequestStatus.COMPLETED)
        self.assertFalse(location.is_sharing)
        self.assertEqual(RewardTransaction.objects.filter(delivery=self.delivery).count(), 1)
        self.assertEqual(listing.status, FoodListing.FoodStatus.COLLECTED)
        self.assertEqual(listing.servings, 0)

        repeated = self.confirm()
        self.assertEqual(repeated.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(RewardTransaction.objects.filter(delivery=self.delivery).count(), 1)
        listing.refresh_from_db()
        self.assertEqual(listing.status, FoodListing.FoodStatus.COLLECTED)
        self.assertEqual(listing.servings, 0)

    def test_wrong_receiver_cannot_confirm_delivery(self):
        other_receiver = User.objects.create_user(
            username="otherreceiver", email="otherreceiver@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])

        response = self.confirm(receiver=other_receiver)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, Delivery.DeliveryStatus.IN_TRANSIT)

    def test_invalid_or_expired_qr_token_is_rejected(self):
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])
        invalid = self.confirm(token="modified-or-forged-token")
        self.assertEqual(invalid.status_code, status.HTTP_400_BAD_REQUEST)

        from unittest.mock import patch
        token = make_delivery_confirmation_token(self.delivery.pk)
        with patch("deliveries.views.DELIVERY_CONFIRMATION_MAX_AGE", -1):
            expired = self.confirm(token=token)
        self.assertEqual(expired.status_code, status.HTTP_400_BAD_REQUEST)

    def test_confirmation_requires_in_transit_status(self):
        response = self.confirm()
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, Delivery.DeliveryStatus.ASSIGNED)

    def test_volunteer_cannot_mark_delivery_delivered(self):
        self.client.force_authenticate(user=self.volunteer)
        response = self.client.post(
            f"/api/deliveries/{self.delivery.pk}/update-status/",
            {"status": "DELIVERED"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, Delivery.DeliveryStatus.ASSIGNED)

    def test_invalid_status_type_returns_validation_error(self):
        self.client.force_authenticate(user=self.volunteer)
        response = self.client.post(
            f"/api/deliveries/{self.delivery.pk}/update-status/",
            {"status": None},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_cancelled_delivery_can_be_reassigned_without_releasing_servings(self):
        listing = self.delivery.food_request.food_listing
        listing.servings = 3  # Two servings are reserved for this request.
        listing.save(update_fields=["servings"])
        self.client.force_authenticate(user=self.volunteer)
        cancelled = self.client.post(
            f"/api/deliveries/{self.delivery.pk}/update-status/",
            {"status": "CANCELLED"},
            format="json",
        )
        self.assertEqual(cancelled.status_code, status.HTTP_200_OK)
        listing.refresh_from_db()
        self.assertEqual(listing.servings, 3)

        replacement_volunteer = User.objects.create_user(
            username="replacementvolunteer", email="replacement@example.com",
            password="TestPass123!", role="VOLUNTEER"
        )
        self.client.force_authenticate(user=self.donor)
        reassigned = self.client.post(
            "/api/deliveries/assign/",
            {
                "food_request": self.delivery.food_request_id,
                "volunteer": replacement_volunteer.pk,
            },
            format="json",
        )

        self.assertEqual(reassigned.status_code, status.HTTP_201_CREATED)
        self.delivery.refresh_from_db()
        listing.refresh_from_db()
        self.assertEqual(reassigned.data["id"], self.delivery.pk)
        self.assertEqual(self.delivery.volunteer, replacement_volunteer)
        self.assertEqual(self.delivery.status, Delivery.DeliveryStatus.ASSIGNED)
        self.assertEqual(listing.servings, 3)

    def test_receiver_can_cancel_accepted_request_after_assignment_cancel_once(self):
        listing = self.delivery.food_request.food_listing
        listing.servings = 3
        listing.save(update_fields=["servings"])
        self.client.force_authenticate(user=self.volunteer)
        response = self.client.post(
            f"/api/deliveries/{self.delivery.pk}/update-status/",
            {"status": "CANCELLED"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        listing.refresh_from_db()
        self.assertEqual(listing.servings, 3)

        self.client.force_authenticate(user=self.receiver)
        cancel_url = f"/api/orders/my-requests/{self.delivery.food_request_id}/cancel/"
        response = self.client.post(cancel_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.delivery.food_request.refresh_from_db()
        listing.refresh_from_db()
        self.assertEqual(self.delivery.food_request.status, FoodRequest.RequestStatus.CANCELLED)
        self.assertEqual(listing.servings, 5)

        repeated = self.client.post(cancel_url)
        self.assertEqual(repeated.status_code, status.HTTP_400_BAD_REQUEST)
        listing.refresh_from_db()
        self.assertEqual(listing.servings, 5)

    def test_assigned_volunteer_can_get_delivery_qr_image(self):
        self.client.force_authenticate(user=self.volunteer)
        response = self.client.get(f"/api/deliveries/{self.delivery.pk}/qr-code/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response["Content-Type"], "image/png")

    def test_only_assigned_volunteer_can_get_delivery_qr_image(self):
        another_volunteer = User.objects.create_user(
            username="qrnotassigned", email="qrnotassigned@example.com",
            password="TestPass123!", role="VOLUNTEER"
        )
        self.client.force_authenticate(user=another_volunteer)

        response = self.client.get(f"/api/deliveries/{self.delivery.pk}/qr-code/")

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_volunteer_cannot_confirm_delivery_qr(self):
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])

        response = self.confirm(receiver=self.volunteer)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.delivery.refresh_from_db()
        self.assertEqual(self.delivery.status, Delivery.DeliveryStatus.IN_TRANSIT)

    def test_confirmation_collects_listing_and_cancels_only_its_active_siblings(self):
        self.delivery.status = Delivery.DeliveryStatus.IN_TRANSIT
        self.delivery.save(update_fields=["status"])

        pending_receiver = User.objects.create_user(
            username="pendingreceiver", email="pendingreceiver@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        pending_request = FoodRequest.objects.create(
            food_listing=self.delivery.food_request.food_listing,
            receiver=pending_receiver,
            requested_servings=1,
            status=FoodRequest.RequestStatus.PENDING,
        )
        accepted_receiver = User.objects.create_user(
            username="acceptedreceiver", email="acceptedreceiver@example.com",
            password="TestPass123!", role="RECEIVER"
        )
        accepted_request = FoodRequest.objects.create(
            food_listing=self.delivery.food_request.food_listing,
            receiver=accepted_receiver,
            requested_servings=1,
            status=FoodRequest.RequestStatus.ACCEPTED,
        )
        sibling_volunteer = User.objects.create_user(
            username="siblingvolunteer", email="siblingvolunteer@example.com",
            password="TestPass123!", role="VOLUNTEER"
        )
        sibling_delivery = Delivery.objects.create(
            food_request=accepted_request,
            volunteer=sibling_volunteer,
            status=Delivery.DeliveryStatus.IN_TRANSIT,
        )
        sibling_location = DeliveryLocation.objects.create(
            delivery=sibling_delivery, latitude=11.35, longitude=77.72
        )

        unrelated_listing = FoodListing.objects.create(
            donor=self.donor,
            food_name="Unrelated listing",
            description="Keep this request active",
            category="COOKED",
            quantity=1,
            quantity_unit="kg",
            servings=4,
            prepared_at=timezone.now() - timedelta(hours=1),
            expiry_time=timezone.now() + timedelta(hours=4),
            pickup_address="Other address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
        )
        unrelated_request = FoodRequest.objects.create(
            food_listing=unrelated_listing,
            receiver=pending_receiver,
            requested_servings=1,
            status=FoodRequest.RequestStatus.PENDING,
        )
        unrelated_delivery = Delivery.objects.create(
            food_request=unrelated_request,
            volunteer=sibling_volunteer,
            status=Delivery.DeliveryStatus.ACCEPTED,
        )
        unrelated_location = DeliveryLocation.objects.create(
            delivery=unrelated_delivery, latitude=11.36, longitude=77.73
        )

        response = self.confirm()
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        listing = self.delivery.food_request.food_listing
        listing.refresh_from_db()
        pending_request.refresh_from_db()
        accepted_request.refresh_from_db()
        sibling_delivery.refresh_from_db()
        sibling_location.refresh_from_db()
        unrelated_request.refresh_from_db()
        unrelated_delivery.refresh_from_db()
        unrelated_location.refresh_from_db()
        self.assertEqual(listing.status, FoodListing.FoodStatus.COLLECTED)
        self.assertEqual(listing.servings, 0)
        self.assertEqual(pending_request.status, FoodRequest.RequestStatus.CANCELLED)
        self.assertEqual(accepted_request.status, FoodRequest.RequestStatus.CANCELLED)
        self.assertEqual(sibling_delivery.status, Delivery.DeliveryStatus.CANCELLED)
        self.assertFalse(sibling_location.is_sharing)
        self.assertEqual(unrelated_request.status, FoodRequest.RequestStatus.PENDING)
        self.assertEqual(unrelated_delivery.status, Delivery.DeliveryStatus.ACCEPTED)
        self.assertTrue(unrelated_location.is_sharing)

    def test_collected_listing_rejects_new_food_requests(self):
        listing = self.delivery.food_request.food_listing
        listing.status = FoodListing.FoodStatus.COLLECTED
        listing.servings = 0
        listing.save(update_fields=["status", "servings"])

        self.client.force_authenticate(user=self.receiver)
        response = self.client.post(
            "/api/orders/create/",
            {"food_listing": listing.pk, "requested_servings": 1},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(FoodRequest.objects.filter(food_listing=listing).count(), 1)
