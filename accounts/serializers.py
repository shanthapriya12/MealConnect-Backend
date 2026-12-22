from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

User = get_user_model()


class RegisterSerializer(serializers.ModelSerializer):

    password = serializers.CharField(
        write_only=True,
        required=True,
        validators=[validate_password]
    )

    password2 = serializers.CharField(
        write_only=True,
        required=True
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "password",
            "password2",
            "first_name",
            "last_name",
            "role",
            "phone",
            "address",
            "city",
            "state",
            "pincode",
        ]

    def validate(self, attrs):
        if attrs["password"] != attrs["password2"]:
            raise serializers.ValidationError({
                "password": "Passwords do not match."
            })

        role = attrs.get("role", User.Role.RECEIVER)
        if role not in [
            User.Role.DONOR,
            User.Role.RECEIVER,
            User.Role.VOLUNTEER,
        ]:
            raise serializers.ValidationError({
                "role": "Invalid user role."
            })

        return attrs

    def create(self, validated_data):
        validated_data.pop("password2")

        user = User.objects.create_user(
            **validated_data
        )

        return user


class UserProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "phone",
            "address",
            "city",
            "state",
            "pincode",
            "latitude",
            "longitude",
            "is_verified",
            "is_staff",
            "is_active",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "role",
            "is_verified",
            "is_staff",
            "is_active",
            "created_at",
        ]

    def validate_latitude(self, value):
        if value < -90 or value > 90:
            raise serializers.ValidationError("Latitude must be between -90 and 90.")
        return value

    def validate_longitude(self, value):
        if value < -180 or value > 180:
            raise serializers.ValidationError("Longitude must be between -180 and 180.")
        return value


class VolunteerDirectorySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "first_name", "last_name", "phone", "city"]
        read_only_fields = fields
