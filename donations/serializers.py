
from rest_framework import serializers
from .models import Donation


class DonationSerializer(serializers.ModelSerializer):

    donor_name = serializers.CharField(
        source="donor.username",
        read_only=True
    )

    class Meta:
        model = Donation
        fields = [
            "id",
            "donor",
            "donor_name",
            "amount",
            "transaction_reference",
            "status",
            "created_at",
            "verified_at",
        ]

        read_only_fields = [
            "id",
            "donor",
            "donor_name",
            "status",
            "created_at",
            "verified_at",
        ]

    def validate_amount(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Donation amount must be greater than zero."
            )
        return value
