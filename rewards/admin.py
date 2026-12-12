
from django.contrib import admin
from .models import RewardTransaction


@admin.register(RewardTransaction)
class RewardTransactionAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "donor",
        "delivery",
        "points",
        "created_at",
    )

    list_filter = ("created_at",)
    search_fields = ("donor__username", "description")
