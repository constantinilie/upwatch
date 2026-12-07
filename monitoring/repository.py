"""Data access layer for monitoring (like NivelAccesDate / MonitorAccessor).

The only place that queries Monitor and Incident through the ORM. No business rules.
"""
from django.db.models import Count, Q
from django.utils import timezone

from .models import Incident, Monitor


class MonitorRepository:
    # ---------------------------------------------------------------- Monitor

    def _not_deleted(self):
        """Base queryset for every Get / GetAll / Count: soft-deleted monitors are left out."""
        return Monitor.objects.filter(is_deleted=False)

    def _with_details(self):
        return self._not_deleted().select_related("user").annotate(incident_count=Count("incidents"))

    def get_all(self, status=None, search=None):
        """Monitors, with the owner and incident count; optionally filtered by status / search."""
        monitors = self._with_details()
        if status:
            monitors = monitors.filter(status=status)
        if search:
            monitors = monitors.filter(
                Q(name__icontains=search) | Q(url__icontains=search) | Q(user__email__icontains=search)
            )
        return monitors.order_by("user__email", "name")

    def get_by_user(self, user, status=None, search=None):
        """A client's monitors; optionally filtered by status / search (name, URL)."""
        monitors = self._with_details().filter(user=user)
        if status:
            monitors = monitors.filter(status=status)
        if search:
            monitors = monitors.filter(Q(name__icontains=search) | Q(url__icontains=search))
        return monitors.order_by("name")

    def get_by_id(self, pk):
        """A monitor by id, or None if it does not exist."""
        return self._with_details().filter(pk=pk).first()

    def get_by_id_for_user(self, pk, user):
        """A monitor by id, only if it belongs to the client; otherwise None."""
        return self._with_details().filter(pk=pk, user=user).first()

    def add(self, data):
        """Adds a new monitor (AddEntity)."""
        return Monitor.objects.create(**data)

    def update(self, monitor, data):
        """Updates an existing monitor (UpdateEntity)."""
        for field, value in data.items():
            setattr(monitor, field, value)
        monitor.save()
        return monitor

    def soft_delete(self, monitor):
        """Soft delete: only marks the row; incidents, check results and alert events stay in the database.
        It is also stopped (is_active=False, paused) so the scheduler no longer checks it."""
        monitor.is_deleted = True
        monitor.deleted_at = timezone.now()
        monitor.is_active = False
        monitor.status = Monitor.Status.PAUSED
        monitor.save(update_fields=["is_deleted", "deleted_at", "is_active", "status", "updated_at"])
        return monitor

    def count_all(self):
        return self._not_deleted().count()

    def count_by_user(self, user):
        return self._not_deleted().filter(user=user).count()

    def count_by_status(self, status):
        return self._not_deleted().filter(status=status).count()

    def count_monitors_by_status(self):
        rows = self._not_deleted().values("status").annotate(total=Count("id"))
        return {row["status"]: row["total"] for row in rows}

    # ---------------------------------------------------------------- Incident

    def get_incidents(self, status=None):
        """Incidents, with the monitor and its owner (select_related on the FKs); ongoing ones first."""
        incidents = Incident.objects.select_related("monitor__user")
        if status:
            incidents = incidents.filter(status=status)
        return incidents.order_by("status", "-started_at")  # "ongoing" < "resolved" alphabetically

    def get_incidents_for_monitor(self, monitor):
        return Incident.objects.filter(monitor=monitor).order_by("-started_at")

    def count_incidents_by_status(self):
        rows = Incident.objects.values("status").annotate(total=Count("id"))
        return {row["status"]: row["total"] for row in rows}

    def count_ongoing_incidents(self):
        return Incident.objects.filter(status=Incident.Status.ONGOING).count()
