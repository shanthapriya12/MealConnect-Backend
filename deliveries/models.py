
from django.db import models
from django.conf import settings


class Delivery(models.Model):

    class DeliveryStatus(models.TextChoices):
        ASSIGNED = "ASSIGNED", "Assigned"
        ACCEPTED = "ACCEPTED", "Accepted"
        PICKED_UP = "PICKED_UP", "Picked Up"
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        DELIVERED = "DELIVERED", "Delivered"
        CANCELLED = "CANCELLED", "Cancelled"

    food_request = models.OneToOneField(
        "orders.FoodRequest",
        on_delete=models.CASCADE,
        related_name="delivery"
    )

    volunteer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="deliveries"
    )

    status = models.CharField(
        max_length=20,
        choices=DeliveryStatus.choices,
        default=DeliveryStatus.ASSIGNED
    )

    pickup_time = models.DateTimeField(null=True, blank=True)
    delivered_time = models.DateTimeField(null=True, blank=True)

    notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Delivery #{self.id} - {self.status}"
    
class DeliveryLocation(models.Model):
    delivery = models.OneToOneField(
        Delivery,
        on_delete=models.CASCADE,
        related_name="live_location"
    )

    latitude = models.DecimalField(
        max_digits=12,
        decimal_places=8
    )

    longitude = models.DecimalField(
        max_digits=12,
        decimal_places=8
    )

    is_sharing = models.BooleanField(default=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Location for Delivery #{self.delivery.id}"
