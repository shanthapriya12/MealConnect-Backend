
from rest_framework import serializers
from .models import Review


class ReviewSerializer(serializers.ModelSerializer):
    donor_name = serializers.CharField(
        source="donor.username",
        read_only=True
    )

    receiver_name = serializers.CharField(
        source="receiver.username",
        read_only=True
    )

    food_name = serializers.CharField(
        source="food_request.food_listing.food_name",
        read_only=True
    )

    class Meta:
        model = Review
        fields = [
            "id",
            "donor",
            "donor_name",
            "receiver",
            "receiver_name",
            "food_request",
            "food_name",
            "rating",
            "comment",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "donor",
            "receiver",
            "created_at",
        ]

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError(
                "Rating must be between 1 and 5."
            )
        return value
