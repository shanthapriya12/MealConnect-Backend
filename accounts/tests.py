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
                "username": "logintest",
                "password": "TestPass123!"
            },
            format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)