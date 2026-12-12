
from django.urls import path

from .views import (
    VolunteerDeliveryListView,
    DeliveryAssignmentView,
    DeliveryStatusUpdateView,
)
from .views import (
    VolunteerLocationUpdateView,
    ReceiverLiveLocationView,
)
urlpatterns = [
    path(
        "my-deliveries/",
        VolunteerDeliveryListView.as_view(),
        name="volunteer-deliveries"
    ),
    path(
        "assign/",
        DeliveryAssignmentView.as_view(),
        name="delivery-assign"
    ),
    path(
        "<int:pk>/update-status/",
        DeliveryStatusUpdateView.as_view(),
        name="delivery-update-status"
    ),
    path(
    "<int:delivery_id>/update-location/",
    VolunteerLocationUpdateView.as_view(),
    name="update-delivery-location"
),

path(
    "<int:delivery_id>/live-location/",
    ReceiverLiveLocationView.as_view(),
    name="receiver-live-location"
),
]
