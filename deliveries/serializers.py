
from rest_framework import serializers
from .models import Delivery


class DeliverySerializer(serializers.ModelSerializer):
    volunteer_name = serializers.CharField(
        source="volunteer.username",
        read_only=True
    )

    receiver_name = serializers.CharField(
        source="food_request.receiver.username",
        read_only=True
    )

    food_name = serializers.CharField(
        source="food_request.food_listing.food_name",
        read_only=True
    )

    class Meta:
        model = Delivery
        fields = [
            "id",
            "food_request",
            "food_name",
            "receiver_name",
            "volunteer",
            "volunteer_name",
            "status",
            "pickup_time",
            "delivered_time",
            "notes",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "volunteer",
            "status",
            "pickup_time",
            "delivered_time",
            "created_at",
            "updated_at",
        ]

from .models import DeliveryLocation


class DeliveryLocationSerializer(serializers.ModelSerializer):

    class Meta:
        model = DeliveryLocation
        fields = [
            "latitude",
            "longitude",
            "is_sharing",
            "updated_at",
        ]

        read_only_fields = [
            "is_sharing",
            "updated_at",
        ]

    def validate_latitude(self, value):
        if value < -90 or value > 90:
            raise serializers.ValidationError(
                "Latitude must be between -90 and 90."
            )
        return value

    def validate_longitude(self, value):
        if value < -180 or value > 180:
            raise serializers.ValidationError(
                "Longitude must be between -180 and 180."
            )
        return value
