from django.contrib import admin
from .models import Donation


@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "donor",
        "amount",
        "transaction_reference",
        "status",
        "verified_by",
        "created_at",
    )

    list_filter = ("status", "created_at")
    search_fields = (
        "donor__username",
        "transaction_reference",
    )

    readonly_fields = ("created_at", "verified_at")