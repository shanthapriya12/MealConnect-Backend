from django.urls import path

from .views import (
    VolunteerDeliveryListView,
    DonorDeliveryListView,
    DeliveryAssignmentView,
    DeliveryStatusUpdateView,
    DeliveryQrView,
    VerifyDeliveryQrView,
    VolunteerLocationUpdateView,
    ReceiverLiveLocationView,
)

urlpatterns = [
    path("my-deliveries/", VolunteerDeliveryListView.as_view(), name="volunteer-deliveries"),
    path("donor-deliveries/", DonorDeliveryListView.as_view(), name="donor-deliveries"),
    path("assign/", DeliveryAssignmentView.as_view(), name="delivery-assign"),
    path("<int:pk>/update-status/", DeliveryStatusUpdateView.as_view(), name="delivery-update-status"),
    path("<int:pk>/qr/", DeliveryQrView.as_view(), name="delivery-qr"),
    path("verify-qr/", VerifyDeliveryQrView.as_view(), name="verify-delivery-qr"),
    path("<int:delivery_id>/update-location/", VolunteerLocationUpdateView.as_view(), name="update-delivery-location"),
    path("<int:delivery_id>/live-location/", ReceiverLiveLocationView.as_view(), name="receiver-live-location"),
]
