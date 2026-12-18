
from django.urls import path

from .views import (
    FoodListCreateView,
    FoodDetailView,
    MyFoodListingsView,
)

urlpatterns = [
    path(
        "my-listings/",
        MyFoodListingsView.as_view(),
        name="my-food-listings",
    ),
    path(
        "",
        FoodListCreateView.as_view(),
        name="food-list-create"
    ),

    path(
        "<int:pk>/",
        FoodDetailView.as_view(),
        name="food-detail"
    ),
]
