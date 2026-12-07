"""Business logic for monitoring. Data access goes through the injected MonitorRepository.

The application rules live here (e.g. pausing a monitor, the monitor limits of the client's plan).
"""
from django.core.exceptions import ValidationError

from .models import Incident, Monitor


class MonitorService:
    def __init__(self, repository, billing_service):
        self.repository = repository
        self.billing_service = billing_service

    # ---------------------------------------------------------------- Monitor

    def monitor_list(self, status=None, search=None):
        """Index: monitors, optionally filtered by status and search (name, URL, owner email)."""
        if status not in Monitor.Status.values:
            status = None
        return self.repository.get_all(status, (search or "").strip() or None)

    def monitor_list_for_user(self, user, status=None, search=None):
        """A client's monitors (back office client page, client API)."""
        if status not in Monitor.Status.values:
            status = None
        return self.repository.get_by_user(user, status, (search or "").strip() or None)

    def monitor_get(self, pk):
        """Details / Edit: a monitor by id, or None."""
        return self.repository.get_by_id(pk)

    def monitor_get_for_user(self, pk, user):
        """One of the client's monitors by id, or None (also when it belongs to another client)."""
        return self.repository.get_by_id_for_user(pk, user)

    def monitor_create(self, data):
        """Create: `data` = form.cleaned_data."""
        return self.repository.add(data)

    def monitor_update(self, monitor, data):
        """Edit: `data` = form.cleaned_data."""
        return self.repository.update(monitor, data)

    def _active_plan(self, user):
        """The plan of the client's active subscription; without one the client cannot create / edit monitors."""
        subscription = self.billing_service.active_subscription_for_user(user)
        if subscription is None:
            raise ValidationError("Nu ai un abonament activ. Alege un plan ca să poți adăuga monitoare.")
        return subscription.plan

    def _check_interval(self, plan, interval_sec):
        minimum = plan.min_check_interval_sec
        if interval_sec < minimum:
            raise ValidationError(
                {"interval_sec": f"Planul {plan.name} permite un interval de minim {minimum} de secunde."}
            )

    def monitor_create_for_user(self, user, data):
        """Create from the client API: the owner is the client and the limits come from their plan.

        Rules: an active subscription, at most plan.max_monitors monitors, interval >= plan.min_check_interval_sec.
        """
        plan = self._active_plan(user)
        if self.repository.count_by_user(user) >= plan.max_monitors:
            raise ValidationError(
                f"Ai atins limita de {plan.max_monitors} monitoare a planului {plan.name}. Alege un plan superior."
            )
        self._check_interval(plan, data.get("interval_sec", Monitor._meta.get_field("interval_sec").default))
        return self.repository.add({**data, "user": user})

    def monitor_update_for_user(self, monitor, data):
        """Update from the client API: the same interval rules as on create."""
        plan = self._active_plan(monitor.user)
        self._check_interval(plan, data.get("interval_sec", monitor.interval_sec))
        return self.repository.update(monitor, data)

    def monitor_set_active(self, monitor, is_active):
        """Pauses / resumes a monitor (e.g. an abusive one or one that targets the wrong site).

        A paused monitor is no longer checked; when resumed its status goes back to "pending" until the first check.
        """
        if monitor.is_active == is_active:
            state = "activ" if is_active else "pe pauză"
            raise ValidationError(f"Monitorul „{monitor.name}” este deja {state}.")
        status = Monitor.Status.PENDING if is_active else Monitor.Status.PAUSED
        return self.repository.update(monitor, {"is_active": is_active, "status": status})

    def monitor_delete(self, monitor):
        """Soft delete. A monitor cannot be hard-deleted: incidents, check results, alert events and
        status page entries reference it with CASCADE, so a physical delete would wipe its history."""
        if monitor.is_deleted:
            raise ValidationError(f"Monitorul „{monitor.name}” este deja șters.")
        return self.repository.soft_delete(monitor)

    def monitor_status_counts(self):
        return self.repository.count_monitors_by_status()

    def monitor_count(self):
        return self.repository.count_all()

    def monitor_down_count(self):
        return self.repository.count_by_status(Monitor.Status.DOWN)

    # ---------------------------------------------------------------- Incident

    def incident_list(self, status=None):
        if status not in Incident.Status.values:
            status = None
        return self.repository.get_incidents(status)

    def incident_list_for_monitor(self, monitor):
        return self.repository.get_incidents_for_monitor(monitor)

    def incident_status_counts(self):
        return self.repository.count_incidents_by_status()

    def ongoing_incident_count(self):
        return self.repository.count_ongoing_incidents()
