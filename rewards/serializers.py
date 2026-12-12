
from rest_framework import serializers
from .models import RewardTransaction


class RewardTransactionSerializer(serializers.ModelSerializer):
    donor_name = serializers.CharField(
        source="donor.username",
        read_only=True
    )

    food_name = serializers.CharField(
        source="delivery.food_request.food_listing.food_name",
        read_only=True
    )

    class Meta:
        model = RewardTransaction
        fields = [
            "id",
            "donor",
            "donor_name",
            "delivery",
            "food_name",
            "points",
            "description",
            "created_at",
        ]

        read_only_fields = fields
