
from django.db import models
from django.conf import settings


class RewardTransaction(models.Model):

    donor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reward_transactions"
    )

    delivery = models.OneToOneField(
        "deliveries.Delivery",
        on_delete=models.CASCADE,
        related_name="reward"
    )

    points = models.PositiveIntegerField()

    description = models.CharField(
        max_length=255,
        default="Points earned for successful food donation"
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.donor.username} - {self.points} points"
