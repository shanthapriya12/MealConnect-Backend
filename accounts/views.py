
from rest_framework import generics, permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenObtainPairView

from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404

from .serializers import (
    RegisterSerializer,
    UserProfileSerializer,
    VolunteerDirectorySerializer,
)
from .permissions import IsMealConnectAdmin

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class LoginView(TokenObtainPairView):
    permission_classes = [permissions.AllowAny]


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        return Response({
            "message": "Logout successful. Please discard your access and refresh tokens."
        })


class IsDonor(permissions.BasePermission):
    def has_permission(self, request, view):
        return request.user.is_authenticated and (
            request.user.role == User.Role.DONOR
            or IsMealConnectAdmin().has_permission(request, view)
        )


class VolunteerDirectoryView(generics.ListAPIView):
    serializer_class = VolunteerDirectorySerializer
    permission_classes = [permissions.IsAuthenticated, IsDonor]

    def get_queryset(self):
        return User.objects.filter(
            role=User.Role.VOLUNTEER,
            is_active=True,
        ).order_by("username")


class AdminUserListView(generics.ListAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsMealConnectAdmin]

    def get_queryset(self):
        return User.objects.all().order_by("username")


class AdminUserRoleUpdateView(APIView):
    permission_classes = [IsMealConnectAdmin]

    def patch(self, request, pk):
        user = get_object_or_404(User, pk=pk)
        if user.is_superuser and not request.user.is_superuser:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only a superuser can change another superuser's role.")
        role = request.data.get("role")
        if role not in User.Role.values:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"role": "Choose a valid user role."})
        if user.pk == request.user.pk and user.role == User.Role.ADMIN and role != User.Role.ADMIN:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"role": "You cannot remove your own administrator role."})
        if role == User.Role.ADMIN:
            user.is_staff = True
        elif user.role == User.Role.ADMIN and not user.is_superuser:
            user.is_staff = False
        user.role = role
        user.save(update_fields=["role", "is_staff"])
        return Response(UserProfileSerializer(user).data)
