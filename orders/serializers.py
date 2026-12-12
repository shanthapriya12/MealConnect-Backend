
from rest_framework import serializers
from django.utils import timezone
from .models import FoodRequest


class FoodRequestSerializer(serializers.ModelSerializer):
    receiver_name = serializers.CharField(
        source="receiver.username",
        read_only=True
    )

    food_name = serializers.CharField(
        source="food_listing.food_name",
        read_only=True
    )

    class Meta:
        model = FoodRequest
        fields = [
            "id",
            "food_listing",
            "food_name",
            "receiver",
            "receiver_name",
            "requested_servings",
            "message",
            "status",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "receiver",
            "status",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        food_listing = attrs.get("food_listing")

        if food_listing:
            if food_listing.status != "AVAILABLE":
                raise serializers.ValidationError({
                    "food_listing": "This food is no longer available."
                })

            if food_listing.expiry_time <= timezone.now():
                raise serializers.ValidationError({
                    "food_listing": "This food listing has expired."
                })

            requested_servings = attrs.get("requested_servings", 0)

            if requested_servings <= 0:
                raise serializers.ValidationError({
                    "requested_servings": "Requested servings must be greater than zero."
                })

            if requested_servings > food_listing.servings:
                raise serializers.ValidationError({
                    "requested_servings": "Requested servings exceed available servings."
                })

        return attrs
