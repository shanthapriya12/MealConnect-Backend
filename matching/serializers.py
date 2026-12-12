
from rest_framework import serializers
from food.models import FoodListing


class FoodMatchSerializer(serializers.ModelSerializer):
    donor_name = serializers.CharField(
        source="donor.username",
        read_only=True
    )

    distance_km = serializers.FloatField(read_only=True)

    class Meta:
        model = FoodListing
        fields = [
            "id",
            "donor",
            "donor_name",
            "food_name",
            "description",
            "category",
            "quantity",
            "quantity_unit",
            "servings",
            "prepared_at",
            "expiry_time",
            "pickup_address",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "distance_km",
        ]
