
from django.urls import path

from .views import (
    DonorRewardHistoryView,
    DonorRewardSummaryView,
)

urlpatterns = [
    path(
        "history/",
        DonorRewardHistoryView.as_view(),
        name="donor-reward-history"
    ),
    path(
        "summary/",
        DonorRewardSummaryView.as_view(),
        name="donor-reward-summary"
    ),
]
