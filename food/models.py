
from django.db import models
from django.conf import settings
from django.utils import timezone


class FoodListing(models.Model):

    class FoodCategory(models.TextChoices):
        COOKED = "COOKED", "Cooked Food"
        RAW = "RAW", "Raw Food"
        PACKAGED = "PACKAGED", "Packaged Food"
        BAKERY = "BAKERY", "Bakery Items"
        FRUITS = "FRUITS", "Fruits"
        VEGETABLES = "VEGETABLES", "Vegetables"
        OTHER = "OTHER", "Other"

    class FoodStatus(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        RESERVED = "RESERVED", "Reserved"
        COLLECTED = "COLLECTED", "Collected"
        EXPIRED = "EXPIRED", "Expired"

    donor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="food_listings"
    )

    food_name = models.CharField(max_length=200)

    description = models.TextField()

    category = models.CharField(
        max_length=20,
        choices=FoodCategory.choices,
        default=FoodCategory.COOKED
    )

    quantity = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    quantity_unit = models.CharField(
        max_length=30,
        default="kg"
    )

    servings = models.PositiveIntegerField()

    prepared_at = models.DateTimeField()

    expiry_time = models.DateTimeField()

    image = models.ImageField(
        upload_to="food_images/",
        blank=True,
        null=True
    )

    pickup_address = models.TextField()

    city = models.CharField(max_length=100)

    state = models.CharField(max_length=100)

    pincode = models.CharField(max_length=10)

    latitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    longitude = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        null=True,
        blank=True
    )

    status = models.CharField(
        max_length=20,
        choices=FoodStatus.choices,
        default=FoodStatus.AVAILABLE
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    def is_expired(self):
        return self.expiry_time <= timezone.now()

    def __str__(self):
        return f"{self.food_name} - {self.donor.username}"
