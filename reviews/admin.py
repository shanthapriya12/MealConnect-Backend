
from django.contrib import admin
from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "donor",
        "receiver",
        "food_request",
        "rating",
        "created_at",
    )

    list_filter = ("rating", "created_at")

    search_fields = (
        "donor__username",
        "receiver__username",
        "comment",
    )
