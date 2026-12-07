"""Data access layer for monitoring (like NivelAccesDate / MonitorAccessor).

The only place that queries Monitor and Incident through the ORM. No business rules.
"""
from django.db.models import Count, Q
from django.utils import timezone

from .models import Incident, Monitor


# ---------------------------------------------------------------- Monitor

def _not_deleted():
    """Base queryset for every Get / GetAll / Count: soft-deleted monitors are left out."""
    return Monitor.objects.filter(is_deleted=False)


def _with_details():
    return _not_deleted().select_related("user").annotate(incident_count=Count("incidents"))


def get_all(status=None, search=None):
    """Monitors, with the owner and incident count; optionally filtered by status / search."""
    monitors = _with_details()
    if status:
        monitors = monitors.filter(status=status)
    if search:
        monitors = monitors.filter(
            Q(name__icontains=search) | Q(url__icontains=search) | Q(user__email__icontains=search)
        )
    return monitors.order_by("user__email", "name")


def get_by_user(user, status=None, search=None):
    """A client's monitors; optionally filtered by status / search (name, URL)."""
    monitors = _with_details().filter(user=user)
    if status:
        monitors = monitors.filter(status=status)
    if search:
        monitors = monitors.filter(Q(name__icontains=search) | Q(url__icontains=search))
    return monitors.order_by("name")


def get_by_id(pk):
    """A monitor by id, or None if it does not exist."""
    return _with_details().filter(pk=pk).first()


def get_by_id_for_user(pk, user):
    """A monitor by id, only if it belongs to the client; otherwise None."""
    return _with_details().filter(pk=pk, user=user).first()


def add(data):
    """Adds a new monitor (AddEntity)."""
    return Monitor.objects.create(**data)


def update(monitor, data):
    """Updates an existing monitor (UpdateEntity)."""
    for field, value in data.items():
        setattr(monitor, field, value)
    monitor.save()
    return monitor


def soft_delete(monitor):
    """Soft delete: only marks the row; incidents, check results and alert events stay in the database.
    It is also stopped (is_active=False, paused) so the scheduler no longer checks it."""
    monitor.is_deleted = True
    monitor.deleted_at = timezone.now()
    monitor.is_active = False
    monitor.status = Monitor.Status.PAUSED
    monitor.save(update_fields=["is_deleted", "deleted_at", "is_active", "status", "updated_at"])
    return monitor


def count_all():
    return _not_deleted().count()


def count_by_user(user):
    return _not_deleted().filter(user=user).count()


def count_by_status(status):
    return _not_deleted().filter(status=status).count()


def count_monitors_by_status():
    rows = _not_deleted().values("status").annotate(total=Count("id"))
    return {row["status"]: row["total"] for row in rows}


# ---------------------------------------------------------------- Incident

def get_incidents(status=None):
    """Incidents, with the monitor and its owner (select_related on the FKs); ongoing ones first."""
    incidents = Incident.objects.select_related("monitor__user")
    if status:
        incidents = incidents.filter(status=status)
    return incidents.order_by("status", "-started_at")  # "ongoing" < "resolved" alphabetically


def get_incidents_for_monitor(monitor):
    return Incident.objects.filter(monitor=monitor).order_by("-started_at")


def count_incidents_by_status():
    rows = Incident.objects.values("status").annotate(total=Count("id"))
    return {row["status"]: row["total"] for row in rows}


def count_ongoing_incidents():
    return Incident.objects.filter(status=Incident.Status.ONGOING).count()
