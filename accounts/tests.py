from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status


class AccountAPITests(APITestCase):

    def test_user_registration(self):
        url = "/api/accounts/register/"

        data = {
            "username": "newtestuser",
            "email": "newtest@example.com",
            "password": "TestPass123!",
            "password2": "TestPass123!",
            "first_name": "Test",
            "last_name": "User",
            "role": "RECEIVER",
            "phone": "9876543210",
            "address": "Test Address",
            "city": "Erode",
            "state": "Tamil Nadu",
            "pincode": "638001"
        }

        response = self.client.post(url, data, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_login_with_valid_credentials(self):
        from accounts.models import User

        User.objects.create_user(
            username="logintest",
            email="logintest@example.com",
            password="TestPass123!"
        )

        response = self.client.post(
            "/api/accounts/login/",
            {
                "email": "logintest@example.com",
                "password": "TestPass123!"
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_registration_defaults_role_to_receiver_when_omitted(self):
        response = self.client.post(
            "/api/accounts/register/",
            {
                "username": "defaultreceiver",
                "email": "defaultreceiver@example.com",
                "password": "TestPass123!",
                "password2": "TestPass123!",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        from accounts.models import User
        user = User.objects.get(email="defaultreceiver@example.com")
        self.assertEqual(user.role, User.Role.RECEIVER)

    def test_profile_update_cannot_change_role(self):
        from accounts.models import User
        user = User.objects.create_user(
            username="profileuser",
            email="profileuser@example.com",
            password="TestPass123!",
            role=User.Role.RECEIVER,
        )
        self.client.force_authenticate(user=user)

        response = self.client.patch(
            "/api/accounts/profile/",
            {"role": User.Role.DONOR},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        user.refresh_from_db()
        self.assertEqual(user.role, User.Role.RECEIVER)

    def test_donor_can_update_and_retrieve_profile_phone(self):
        from accounts.models import User
        donor = User.objects.create_user(
            username="phoneprofiledonor",
            email="phoneprofiledonor@example.com",
            password="TestPass123!",
            role=User.Role.DONOR,
        )
        self.client.force_authenticate(user=donor)

        update_response = self.client.patch(
            "/api/accounts/profile/",
            {"phone": "+1-555-0102"},
            format="json",
        )
        retrieve_response = self.client.get("/api/accounts/profile/")

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["phone"], "+1-555-0102")
        self.assertEqual(retrieve_response.status_code, status.HTTP_200_OK)
        self.assertEqual(retrieve_response.data["phone"], "+1-555-0102")
        donor.refresh_from_db()
        self.assertEqual(donor.phone, "+1-555-0102")

    def test_profile_rejects_out_of_range_coordinates(self):
        from accounts.models import User
        user = User.objects.create_user(
            username="coordinateuser",
            email="coordinateuser@example.com",
            password="TestPass123!",
            role=User.Role.RECEIVER,
        )
        self.client.force_authenticate(user=user)

        response = self.client.patch(
            "/api/accounts/profile/",
            {"latitude": "91.0", "longitude": "181.0"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_donor_can_list_only_active_volunteers(self):
        from accounts.models import User

        donor = User.objects.create_user(
            username="directorydonor",
            email="directorydonor@example.com",
            password="TestPass123!",
            role=User.Role.DONOR,
        )
        volunteer = User.objects.create_user(
            username="directoryvolunteer",
            email="directoryvolunteer@example.com",
            password="TestPass123!",
            role=User.Role.VOLUNTEER,
            phone="9876543210",
            city="Erode",
        )
        inactive_volunteer = User.objects.create_user(
            username="inactivevolunteer",
            email="inactivevolunteer@example.com",
            password="TestPass123!",
            role=User.Role.VOLUNTEER,
            is_active=False,
        )
        self.client.force_authenticate(user=donor)

        response = self.client.get("/api/accounts/volunteers/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        volunteers = response.data["results"]
        self.assertEqual([item["id"] for item in volunteers], [volunteer.pk])
        self.assertNotIn(inactive_volunteer.pk, [item["id"] for item in volunteers])
        self.assertEqual(volunteers[0]["phone"], "9876543210")

    def test_non_donors_cannot_list_volunteers(self):
        from accounts.models import User

        for role in [User.Role.RECEIVER, User.Role.VOLUNTEER]:
            user = User.objects.create_user(
                username=f"blocked{role.lower()}",
                email=f"blocked{role.lower()}@example.com",
                password="TestPass123!",
                role=role,
            )
            self.client.force_authenticate(user=user)

            response = self.client.get("/api/accounts/volunteers/")

            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
