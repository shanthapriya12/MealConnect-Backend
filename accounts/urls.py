
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    RegisterView,
    LoginView,
    ProfileView,
    LogoutView,
    VolunteerDirectoryView,
    AdminUserListView,
    AdminUserRoleUpdateView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),

    path("login/", LoginView.as_view(), name="login"),

    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),

    path("profile/", ProfileView.as_view(), name="profile"),

    path("logout/", LogoutView.as_view(), name="logout"),

    path("volunteers/", VolunteerDirectoryView.as_view(), name="volunteer-directory"),
    path("admin/users/", AdminUserListView.as_view(), name="admin-users"),
    path("admin/users/<int:pk>/role/", AdminUserRoleUpdateView.as_view(), name="admin-user-role"),
]
