
from django.urls import path
from .views import FoodMatchingView

urlpatterns = [
    path("", FoodMatchingView.as_view(), name="food-matching"),
]
