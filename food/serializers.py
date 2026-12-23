
from rest_framework import serializers
from django.utils import timezone
from .models import FoodListing


class FoodListingSerializer(serializers.ModelSerializer):
    donor_name = serializers.CharField(
        source="donor.username",
        read_only=True
    )
    donor_phone = serializers.CharField(
        source="donor.phone",
        read_only=True,
        allow_null=True,
        allow_blank=True,
    )

    is_expired = serializers.SerializerMethodField()

    class Meta:
        model = FoodListing
        fields = [
            "id",
            "donor",
            "donor_name",
            "donor_phone",
            "food_name",
            "description",
            "category",
            "quantity",
            "quantity_unit",
            "servings",
            "prepared_at",
            "expiry_time",
            "image",
            "pickup_address",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "status",
            "is_expired",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "donor",
            "status",
            "is_expired",
            "created_at",
            "updated_at",
        ]

    def get_is_expired(self, obj):
        return obj.is_expired()

    def validate_latitude(self, value):
        if value < -90 or value > 90:
            raise serializers.ValidationError("Latitude must be between -90 and 90.")
        return value

    def validate_longitude(self, value):
        if value < -180 or value > 180:
            raise serializers.ValidationError("Longitude must be between -180 and 180.")
        return value

    def validate(self, attrs):
        instance = self.instance

        prepared_at = attrs.get(
            "prepared_at",
            instance.prepared_at if instance else None
        )

        expiry_time = attrs.get(
            "expiry_time",
            instance.expiry_time if instance else None
        )

        quantity = attrs.get(
            "quantity",
            instance.quantity if instance else None
        )

        servings = attrs.get(
            "servings",
            instance.servings if instance else None
        )

        if prepared_at and prepared_at > timezone.now():
            raise serializers.ValidationError({
                "prepared_at": "Preparation time cannot be in the future."
            })

        if prepared_at and expiry_time and expiry_time <= prepared_at:
            raise serializers.ValidationError({
                "expiry_time": "Expiry time must be after preparation time."
            })

        if expiry_time and expiry_time <= timezone.now():
            raise serializers.ValidationError({
                "expiry_time": "Food expiry time must be in the future."
            })

        if quantity is not None and quantity <= 0:
            raise serializers.ValidationError({
                "quantity": "Quantity must be greater than zero."
            })

        if servings is not None and servings <= 0:
            raise serializers.ValidationError({
                "servings": "Servings must be greater than zero."
            })

        return attrs
