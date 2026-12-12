
import math

from django.utils import timezone
from rest_framework import generics, permissions
from rest_framework.exceptions import ValidationError, PermissionDenied

from food.models import FoodListing
from .serializers import FoodMatchSerializer


def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [float(lat1), float(lon1), float(lat2), float(lon2)]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return earth_radius * c


class FoodMatchingView(generics.ListAPIView):
    serializer_class = FoodMatchSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        user = self.request.user

        if user.role != "RECEIVER":
            raise PermissionDenied(
                "Only receivers can access food matching."
            )

        if user.latitude is None or user.longitude is None:
            raise ValidationError(
                "Please update your profile with latitude and longitude first."
            )

        foods = FoodListing.objects.select_related("donor").filter(
            status="AVAILABLE",
            expiry_time__gt=timezone.now(),
            servings__gt=0
        )

        matches = []

        for food in foods:
            if food.latitude is None or food.longitude is None:
                continue

            distance = calculate_distance(
                user.latitude,
                user.longitude,
                food.latitude,
                food.longitude
            )

            food.distance_km = round(distance, 2)
            matches.append(food)

        matches.sort(
            key=lambda food: (
                food.distance_km,
                food.expiry_time
            )
        )

        return matches
