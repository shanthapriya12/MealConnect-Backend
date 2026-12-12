
from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),

    path("api/accounts/", include("accounts.urls")),
    path("api/food/", include("food.urls")),
    path("api/orders/", include("orders.urls")),
    path("api/deliveries/", include("deliveries.urls")),
    path("api/matching/", include("matching.urls")),
    path("api/rewards/", include("rewards.urls")),
    path("api/reviews/", include("reviews.urls")),
    path("api/donations/", include("donations.urls")),
]
