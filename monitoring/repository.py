"""Data access layer for monitoring (like NivelAccesDate / MonitorAccessor).

The only place that queries Monitor and Incident through the ORM. No business rules.
"""
from datetime import timedelta

from django.db.models import Avg, Case, Count, DateTimeField, ExpressionWrapper, F, IntegerField, Q, Value, When, Window
from django.db.models.functions import RowNumber
from django.utils import timezone

from .models import CheckResult, Incident, Monitor


# Dashboard order for "status": problems first.
STATUS_RANK = Case(
    When(status=Monitor.Status.DOWN, then=Value(0)),
    When(status=Monitor.Status.PENDING, then=Value(1)),
    When(status=Monitor.Status.UP, then=Value(2)),
    default=Value(3),
    output_field=IntegerField(),
)
SORT_ORDERS = {"name": ["name"], "status": [STATUS_RANK, "name"], "last_checked": [F("last_checked_at").desc(nulls_last=True), "name"]}


class MonitorRepository:
    # ---------------------------------------------------------------- Monitor

    def _not_deleted(self):
        """Base queryset for every Get / GetAll / Count: soft-deleted monitors are left out."""
        return Monitor.objects.filter(is_deleted=False)

    def _with_details(self):
        return (
            self._not_deleted()
            .select_related("user")
            .prefetch_related("alert_channels")
            .annotate(incident_count=Count("incidents"))
        )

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

    def get_by_user(self, user, status=None, search=None, sort="name"):
        """A client's monitors; optionally filtered by status / search (name, URL), ordered by SORT_ORDERS[sort]."""
        monitors = self._with_details().filter(user=user)
        if status:
            monitors = monitors.filter(status=status)
        if search:
            monitors = monitors.filter(Q(name__icontains=search) | Q(url__icontains=search))
        return monitors.order_by(*SORT_ORDERS.get(sort, SORT_ORDERS["name"]))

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

    def get_due_monitors(self, now):
        """Active monitors of active clients whose next check time has come (never checked = due now)."""
        next_check = ExpressionWrapper(
            F("last_checked_at") + F("interval_sec") * timedelta(seconds=1), output_field=DateTimeField()
        )
        return (
            self._not_deleted()
            .filter(is_active=True, user__is_active=True)
            .annotate(next_check_at=next_check)
            .filter(Q(last_checked_at__isnull=True) | Q(next_check_at__lte=now))
            .select_related("user")
            .order_by("user_id", "last_checked_at")
        )

    def add_check_result(self, monitor, checked_at, outcome):
        return CheckResult.objects.create(
            monitor=monitor,
            checked_at=checked_at,
            is_up=outcome.is_up,
            status_code=outcome.status_code,
            response_time_ms=outcome.response_time_ms,
            error_message=outcome.error_message,
        )

    def get_recent_checks(self, monitor, limit):
        return CheckResult.objects.filter(monitor=monitor).order_by("-checked_at")[:limit]

    def get_recent_checks_for_monitors(self, monitor_ids, limit):
        """The last `limit` checks of each monitor, in one query (ROW_NUMBER per monitor), newest first."""
        return (
            CheckResult.objects.filter(monitor_id__in=monitor_ids)
            .annotate(row=Window(RowNumber(), partition_by=F("monitor_id"), order_by=F("checked_at").desc()))
            .filter(row__lte=limit)
            .values("monitor_id", "checked_at", "is_up", "response_time_ms")
            .order_by("monitor_id", "-checked_at")
        )

    def get_check_stats_since(self, monitor, since):
        """{"total", "up", "avg_response_ms"} over the checks since `since` (the average counts only successful checks)."""
        return CheckResult.objects.filter(monitor=monitor, checked_at__gte=since).aggregate(
            total=Count("id"),
            up=Count("id", filter=Q(is_up=True)),
            avg_response_ms=Avg("response_time_ms", filter=Q(is_up=True)),
        )

    def get_active_by_user_and_types(self, user, monitor_types):
        return self._not_deleted().filter(user=user, is_active=True, monitor_type__in=monitor_types)

    def get_by_user_with_interval_below(self, user, interval_sec):
        return self._not_deleted().filter(user=user, interval_sec__lt=interval_sec)

    def save_check_state(self, monitor, status, checked_at, status_changed):
        monitor.status = status
        monitor.last_checked_at = checked_at
        fields = ["status", "last_checked_at"]
        if status_changed:
            monitor.last_status_change_at = checked_at
            fields.append("last_status_change_at")
        # Monitor.save() is not used: updated_at should only change when the client edits the monitor.
        Monitor.objects.filter(pk=monitor.pk).update(**{field: getattr(monitor, field) for field in fields})

    # ---------------------------------------------------------------- Incident

    def get_ongoing_incident(self, monitor):
        return Incident.objects.filter(monitor=monitor, status=Incident.Status.ONGOING).first()

    def open_incident(self, monitor, started_at, cause):
        return Incident.objects.create(monitor=monitor, started_at=started_at, cause=cause[:255])

    def resolve_incident(self, incident, resolved_at):
        incident.status = Incident.Status.RESOLVED
        incident.resolved_at = resolved_at
        incident.duration_sec = int((resolved_at - incident.started_at).total_seconds())
        incident.save(update_fields=["status", "resolved_at", "duration_sec"])
        return incident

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
