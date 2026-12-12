from django.urls import path
from .views import ReviewCreateView, DonorReviewListView

urlpatterns = [
    path("create/", ReviewCreateView.as_view(), name="review-create"),
    path("donor-reviews/", DonorReviewListView.as_view(), name="donor-reviews"),
]