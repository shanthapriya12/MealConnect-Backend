
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):

    model = User

    list_display = (
        "id",
        "username",
        "email",
        "role",
        "phone",
        "city",
        "is_verified",
        "is_staff",
    )

    list_filter = (
        "role",
        "is_verified",
        "is_staff",
        "is_active",
    )

    search_fields = (
        "username",
        "email",
        "phone",
        "city",
    )

    ordering = ("-created_at",)

    fieldsets = UserAdmin.fieldsets + (
        (
            "MealConnect Information",
            {
                "fields": (
                    "role",
                    "phone",
                    "address",
                    "city",
                    "state",
                    "pincode",
                    "latitude",
                    "longitude",
                    "is_verified",
                )
            },
        ),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "MealConnect Information",
            {
                "fields": (
                    "email",
                    "role",
                    "phone",
                    "address",
                    "city",
                    "state",
                    "pincode",
                )
            },
        ),
    )
