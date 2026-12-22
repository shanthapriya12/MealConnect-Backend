from rest_framework.permissions import BasePermission


class IsMealConnectAdmin(BasePermission):
    """Require the application ADMIN role and Django administrative status."""

    message = "An authorized MealConnect administrator account is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.role == "ADMIN"
            and (user.is_staff or user.is_superuser)
        )
