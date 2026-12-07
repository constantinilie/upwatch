"""Data access layer for the audit log (read-only)."""
from .models import AuditLog


class AuditRepository:
    def get_entries(self, action=None, search=None):
        entries = AuditLog.objects.select_related("user").order_by("-created_at")
        if action:
            entries = entries.filter(action=action)
        if search:
            entries = entries.filter(user__email__icontains=search)
        return entries

    def get_actions(self):
        """The distinct actions in the log, for the filter."""
        return AuditLog.objects.order_by("action").values_list("action", flat=True).distinct()
