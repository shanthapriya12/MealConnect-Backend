
from django.contrib import admin
from .models import FoodListing


@admin.register(FoodListing)
class FoodListingAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "food_name",
        "donor",
        "category",
        "quantity",
        "quantity_unit",
        "servings",
        "city",
        "status",
        "expiry_time",
        "created_at",
    )

    list_filter = (
        "category",
        "status",
        "city",
        "created_at",
    )

    search_fields = (
        "food_name",
        "donor__username",
        "city",
        "pincode",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )

    ordering = ("-created_at",)
