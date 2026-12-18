
from rest_framework import serializers
from .models import Delivery, DeliveryLocation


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

    volunteer_phone = serializers.SerializerMethodField()
    assigned_at = serializers.DateTimeField(source="created_at", read_only=True)
    request_details = serializers.SerializerMethodField()
    live_location = serializers.SerializerMethodField()

    class Meta:
        model = Delivery
        fields = [
            "id",
            "food_request",
            "food_name",
            "receiver_name",
            "volunteer",
            "volunteer_name",
            "volunteer_phone",
            "status",
            "assigned_at",
            "request_details",
            "live_location",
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

    def get_volunteer_phone(self, obj):
        return obj.volunteer.phone or None

    def get_request_details(self, obj):
        food_request = obj.food_request
        return {
            "id": food_request.pk,
            "requested_servings": food_request.requested_servings,
            "message": food_request.message,
            "status": food_request.status,
            "created_at": food_request.created_at,
            "pickup_address": food_request.food_listing.pickup_address,
            "city": food_request.food_listing.city,
            "state": food_request.food_listing.state,
            "pincode": food_request.food_listing.pincode,
            "destination_address": food_request.receiver.address,
            "destination_city": food_request.receiver.city,
            "destination_state": food_request.receiver.state,
        }

    def get_live_location(self, obj):
        try:
            location = obj.live_location
        except DeliveryLocation.DoesNotExist:
            return None

        if not location.is_sharing:
            return None

        return {
            "latitude": location.latitude,
            "longitude": location.longitude,
            "updated_at": location.updated_at,
        }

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
