
from django.db import models
from django.db.models import Q
from django.conf import settings


class FoodRequest(models.Model):

    class RequestStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACCEPTED = "ACCEPTED", "Accepted"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"
        COMPLETED = "COMPLETED", "Completed"

    food_listing = models.ForeignKey(
        "food.FoodListing",
        on_delete=models.CASCADE,
        related_name="food_requests"
    )

    receiver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="food_requests"
    )

    requested_servings = models.PositiveIntegerField()

    message = models.TextField(blank=True)

    status = models.CharField(
        max_length=20,
        choices=RequestStatus.choices,
        default=RequestStatus.PENDING
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["food_listing", "receiver"],
                condition=Q(status__in=["PENDING", "ACCEPTED"]),
                name="unique_active_food_request_per_receiver_listing",
            ),
        ]

    def __str__(self):
        return f"Request #{self.id} - {self.receiver.username} - {self.status}"
