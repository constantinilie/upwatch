from rest_framework.permissions import BasePermission


class IsClient(BasePermission):
    """Only clients (active, non-staff accounts) use the API; staff have the back office."""

    message = "API-ul este disponibil doar pentru clienți."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_active and not user.is_staff)
