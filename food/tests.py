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

    def test_receiver_cannot_create_food_listing(self):
        receiver = User.objects.create_user(
            username="foodcreatereceiver",
            email="foodcreatereceiver@example.com",
            password="TestPass123!",
            role="RECEIVER",
        )
        self.client.force_authenticate(user=receiver)

        response = self.client.post(
            "/api/food/",
            {"food_name": "Unauthorized listing"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            response.data["detail"],
            "A DONOR account is required to publish food listings.",
        )
        self.assertEqual(FoodListing.objects.count(), 0)

    def test_donor_cannot_update_or_delete_collected_listing(self):
        now = timezone.now()
        listing = FoodListing.objects.create(
            donor=self.donor,
            food_name="Collected Meal",
            description="Already delivered",
            category="COOKED",
            quantity=2,
            quantity_unit="kg",
            servings=0,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=2),
            pickup_address="Test Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
            status=FoodListing.FoodStatus.COLLECTED,
        )

        update_response = self.client.patch(
            f"/api/food/{listing.pk}/",
            {"food_name": "Changed after collection"},
            format="json",
        )
        delete_response = self.client.delete(f"/api/food/{listing.pk}/")

        self.assertEqual(update_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(delete_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(FoodListing.objects.filter(pk=listing.pk).exists())

    def test_food_listing_rejects_out_of_range_coordinates(self):
        now = timezone.now()
        listing = FoodListing.objects.create(
            donor=self.donor,
            food_name="Coordinate Validation Meal",
            description="Coordinate validation",
            category="COOKED",
            quantity=2,
            quantity_unit="kg",
            servings=4,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=2),
            pickup_address="Test Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
        )

        response = self.client.patch(
            f"/api/food/{listing.pk}/",
            {"latitude": "91", "longitude": "181"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_donor_food_history_includes_non_available_own_listings_only(self):
        now = timezone.now()
        own_collected = FoodListing.objects.create(
            donor=self.donor,
            food_name="Collected Food",
            description="Already delivered",
            category="COOKED",
            quantity=1,
            quantity_unit="kg",
            servings=0,
            prepared_at=now - timedelta(hours=2),
            expiry_time=now + timedelta(hours=1),
            pickup_address="Donor Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
            status=FoodListing.FoodStatus.COLLECTED,
        )
        own_expired = FoodListing.objects.create(
            donor=self.donor,
            food_name="Expired Food",
            description="Past expiry",
            category="PACKAGED",
            quantity=1,
            quantity_unit="kg",
            servings=1,
            prepared_at=now - timedelta(days=2),
            expiry_time=now - timedelta(days=1),
            pickup_address="Donor Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
            status=FoodListing.FoodStatus.EXPIRED,
        )
        other_donor = User.objects.create_user(
            username="otherfooddonor",
            email="otherfooddonor@example.com",
            password="TestPass123!",
            role="DONOR",
        )
        other_listing = FoodListing.objects.create(
            donor=other_donor,
            food_name="Another Donor Food",
            description="Private listing",
            category="COOKED",
            quantity=1,
            quantity_unit="kg",
            servings=1,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=1),
            pickup_address="Other Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
        )

        response = self.client.get("/api/food/my-listings/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        listing_ids = {item["id"] for item in response.data["results"]}
        self.assertEqual(listing_ids, {own_collected.pk, own_expired.pk})
        self.assertNotIn(other_listing.pk, listing_ids)

    def test_non_donor_cannot_view_donor_food_history(self):
        receiver = User.objects.create_user(
            username="historyreceiver",
            email="historyreceiver@example.com",
            password="TestPass123!",
            role="RECEIVER",
        )
        self.client.force_authenticate(user=receiver)

        response = self.client.get("/api/food/my-listings/")

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_food_search_filters_api_listings(self):
        now = timezone.now()
        FoodListing.objects.create(
            donor=self.donor,
            food_name="Searchable Vegetable Meals",
            description="Freshly prepared food",
            category="COOKED",
            quantity=2,
            quantity_unit="kg",
            servings=4,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=2),
            pickup_address="Test Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
        )
        self.client.force_authenticate(user=self.donor)

        response = self.client.get("/api/food/?search=Vegetable")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["food_name"], "Searchable Vegetable Meals")

    def test_listing_api_returns_phone_for_actual_donor_and_detail(self):
        self.donor.phone = "+1-555-0100"
        self.donor.save(update_fields=["phone"])
        now = timezone.now()
        listing = FoodListing.objects.create(
            donor=self.donor,
            food_name="Contactable meal",
            description="Fresh meal",
            category="COOKED",
            quantity=2,
            servings=4,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=2),
            pickup_address="Test Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
        )
        receiver = User.objects.create_user(
            username="phone_receiver",
            email="phone_receiver@example.com",
            password="TestPass123!",
            role="RECEIVER",
        )
        self.client.force_authenticate(user=receiver)

        list_response = self.client.get("/api/food/")
        detail_response = self.client.get(f"/api/food/{listing.pk}/")

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(list_response.data["results"][0]["donor_phone"], "+1-555-0100")
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["donor_phone"], "+1-555-0100")
        self.assertNotIn("password", detail_response.data)

    def test_listing_api_returns_blank_phone_when_donor_has_none(self):
        now = timezone.now()
        listing = FoodListing.objects.create(
            donor=self.donor,
            food_name="No phone meal",
            description="Fresh meal",
            category="COOKED",
            quantity=2,
            servings=4,
            prepared_at=now - timedelta(hours=1),
            expiry_time=now + timedelta(hours=2),
            pickup_address="Test Address",
            city="Erode",
            state="Tamil Nadu",
            pincode="638001",
        )
        response = self.client.get(f"/api/food/{listing.pk}/")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["donor_phone"], "")
