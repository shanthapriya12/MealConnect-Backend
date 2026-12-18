
from django.urls import path
from .views import (
    FoodRequestCreateView,
    MyFoodRequestsView,
    DonorFoodRequestsView,
    DonorRequestDecisionView,
    ReceiverRequestCancellationView,
)

urlpatterns = [
    path("create/", FoodRequestCreateView.as_view(), name="food-request-create"),
    path("my-requests/", MyFoodRequestsView.as_view(), name="my-food-requests"),
    path("donor-requests/", DonorFoodRequestsView.as_view(), name="donor-food-requests"),
    path(
        "donor-requests/<int:pk>/decision/",
        DonorRequestDecisionView.as_view(),
        name="donor-request-decision",
    ),
    path(
        "my-requests/<int:pk>/cancel/",
        ReceiverRequestCancellationView.as_view(),
        name="food-request-cancel",
    ),
]
