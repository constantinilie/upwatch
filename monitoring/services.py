"""Business logic for monitoring. Data access goes through the injected MonitorRepository.

The application rules live here (e.g. pausing a monitor, the monitor limits of the client's plan).
"""
import logging
from itertools import groupby

from django.core.exceptions import ValidationError
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from credits.services import CreditService

from alerts.models import AlertEvent

from .models import Incident, Monitor

logger = logging.getLogger(__name__)

HISTORY_CHECKS = 20
DASHBOARD_CHECKS = 40  # checks drawn in each dashboard card
HISTORY_INCIDENTS = 10
UPTIME_WINDOW = timedelta(hours=24)

# Monitor types that only some plans include (Feature.code that unlocks each one).
FEATURE_FOR_TYPE = {Monitor.Type.KEYWORD: "keyword_monitoring", Monitor.Type.SSL: "ssl_monitoring"}


class MonitorService:
    def __init__(self, repository, billing_service, alert_service):
        self.repository = repository
        self.billing_service = billing_service
        self.alert_service = alert_service

    # ---------------------------------------------------------------- Monitor

    def monitor_list(self, status=None, search=None):
        """Index: monitors, optionally filtered by status and search (name, URL, owner email)."""
        if status not in Monitor.Status.values:
            status = None
        return self.repository.get_all(status, (search or "").strip() or None)

    def monitor_list_for_user(self, user, status=None, search=None, sort="name"):
        """A client's monitors (back office client page, client API); sort = name | status | last_checked."""
        if status not in Monitor.Status.values:
            status = None
        return self.repository.get_by_user(user, status, (search or "").strip() or None, sort)

    def recent_checks_by_monitor(self, monitors):
        """{monitor id: {"checks": the last DASHBOARD_CHECKS checks oldest first, "avg_response_ms": average
        response time of the successful ones}} for a dashboard page."""
        result = {monitor.pk: {"checks": [], "avg_response_ms": None} for monitor in monitors}
        for check in self.repository.get_recent_checks_for_monitors(list(result), DASHBOARD_CHECKS):
            result[check["monitor_id"]]["checks"].insert(0, check)  # rows come newest first
        for entry in result.values():
            times = [c["response_time_ms"] for c in entry["checks"] if c["is_up"] and c["response_time_ms"] is not None]
            entry["avg_response_ms"] = round(sum(times) / len(times)) if times else None
        return result

    def monitor_get(self, pk):
        """Details / Edit: a monitor by id, or None."""
        return self.repository.get_by_id(pk)

    def monitor_get_for_user(self, pk, user):
        """One of the client's monitors by id, or None (also when it belongs to another client)."""
        return self.repository.get_by_id_for_user(pk, user)

    def monitor_create(self, data):
        """Create: `data` = form.cleaned_data."""
        monitor = self.repository.add(data)
        logger.info("Monitor created: %s (id %s) for %s", monitor.url, monitor.pk, monitor.user.email)
        return monitor

    def monitor_update(self, monitor, data):
        """Edit: `data` = form.cleaned_data."""
        monitor = self.repository.update(monitor, data)
        logger.info("Monitor updated: %s (id %s)", monitor.url, monitor.pk)
        return monitor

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

    def _check_feature(self, plan, monitor_type):
        """Rule: Keyword / SSL monitors need the plan feature that unlocks them."""
        feature = FEATURE_FOR_TYPE.get(monitor_type)
        if feature and not self.billing_service.plan_has_feature(plan, feature):
            label = Monitor.Type(monitor_type).label
            raise ValidationError(
                {"monitor_type": f"Planul {plan.name} nu include monitoare de tip {label}. Alege un plan superior."}
            )

    def monitor_create_for_user(self, user, data):
        """Create from the client API: the owner is the client and the limits come from their plan.

        Rules: an active subscription, at most plan.max_monitors monitors, interval >= plan.min_check_interval_sec,
        and the monitor type must be included in the plan (features).
        """
        plan = self._active_plan(user)
        self._check_feature(plan, data.get("monitor_type", Monitor.Type.HTTP))
        if self.repository.count_by_user(user) >= plan.max_monitors:
            raise ValidationError(
                f"Ai atins limita de {plan.max_monitors} monitoare a planului {plan.name}. Alege un plan superior."
            )
        self._check_interval(plan, data.get("interval_sec", Monitor._meta.get_field("interval_sec").default))
        channels = self._picked_channels(user, data)
        monitor = self.monitor_create({**data, "user": user})
        # Without an explicit choice a new monitor alerts on every channel the client has.
        self.alert_service.set_monitor_channels(
            monitor, self.alert_service.channel_list(user) if channels is None else channels
        )
        return monitor

    def monitor_update_for_user(self, monitor, data):
        """Update from the client API: the same interval and feature rules as on create."""
        plan = self._active_plan(monitor.user)
        self._check_feature(plan, data.get("monitor_type", monitor.monitor_type))
        self._check_interval(plan, data.get("interval_sec", monitor.interval_sec))
        channels = self._picked_channels(monitor.user, data)
        monitor = self.monitor_update(monitor, data)
        if channels is not None:  # a body without alert_channel_ids keeps the current channels
            self.alert_service.set_monitor_channels(monitor, channels)
        return monitor

    def _picked_channels(self, user, data):
        """Pops alert_channel_ids from the body: None if absent, else the client's channels with those ids."""
        channel_ids = data.pop("alert_channel_ids", None)
        return None if channel_ids is None else self.alert_service.channels_for_monitor(user, channel_ids)

    def monitor_set_active(self, monitor, is_active):
        """Pauses / resumes a monitor (e.g. an abusive one or one that targets the wrong site).

        A paused monitor is no longer checked; when resumed its status goes back to "pending" until the first check.
        """
        if monitor.is_active == is_active:
            state = "activ" if is_active else "pe pauză"
            raise ValidationError(f"Monitorul „{monitor.name}” este deja {state}.")
        status = Monitor.Status.PENDING if is_active else Monitor.Status.PAUSED
        monitor = self.repository.update(monitor, {"is_active": is_active, "status": status})
        logger.info("Monitor %s (id %s) %s", monitor.url, monitor.pk, "resumed" if is_active else "paused")
        return monitor

    def monitor_delete(self, monitor):
        """Soft delete. A monitor cannot be hard-deleted: incidents, check results, alert events and
        status page entries reference it with CASCADE, so a physical delete would wipe its history."""
        if monitor.is_deleted:
            raise ValidationError(f"Monitorul „{monitor.name}” este deja șters.")
        monitor = self.repository.soft_delete(monitor)
        logger.info("Monitor deleted (soft): %s (id %s)", monitor.url, monitor.pk)
        return monitor

    def estimated_monthly_credits(self, user):
        """What the client's active monitors cost in a month at their current intervals."""
        return sum(
            CreditService.estimated_monthly_cost(monitor.monitor_type, monitor.interval_sec)
            for monitor in self.repository.get_by_user(user)
            if monitor.is_active
        )

    def monitor_history(self, monitor):
        """What the client sees on the monitor page: uptime and average response time over the last 24 h,
        the latest checks and the latest incidents. Uptime is None before the first check."""
        stats = self.repository.get_check_stats_since(monitor, timezone.now() - UPTIME_WINDOW)
        uptime = round(100 * stats["up"] / stats["total"], 2) if stats["total"] else None
        avg = stats["avg_response_ms"]
        return {
            "uptime_24h": uptime,
            "avg_response_ms_24h": round(avg) if avg is not None else None,
            "checks": self.repository.get_recent_checks(monitor, HISTORY_CHECKS),
            "incidents": self.repository.get_incidents_for_monitor(monitor)[:HISTORY_INCIDENTS],
        }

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


class CheckService:
    """The check engine: runs every monitor that is due and pays for the checks with credits.

    For each client: add the plan's monthly credits if this month's grant is missing, then run as many
    due checks as the balance can pay for (the rest wait until credits arrive), save each result,
    open an incident on up→down, close it on down→up, and record the credits spent.
    """

    def __init__(self, repository, checker, billing_service, credit_service, alert_service):
        self.repository = repository
        self.checker = checker
        self.billing_service = billing_service
        self.credit_service = credit_service
        self.alert_service = alert_service

    def run_due_checks(self):
        """One run over all due monitors. Returns {"checked": n, "skipped_no_credits": n, "skipped_no_plan": n}."""
        summary = {"checked": 0, "skipped_no_credits": 0, "skipped_no_plan": 0}
        due = self.repository.get_due_monitors(timezone.now())
        for user, monitors in groupby(due, key=lambda monitor: monitor.user):
            monitors = list(monitors)
            subscription = self.billing_service.active_subscription_for_user(user)
            if subscription is None:
                summary["skipped_no_plan"] += len(monitors)
                continue
            try:
                checked, skipped = self._run_for_client(user, subscription.plan, monitors)
            except Exception:  # one client's failure (rolled back) must not stop the checks of the others
                logger.exception("Check run failed for %s", user.email)
                continue
            summary["checked"] += checked
            summary["skipped_no_credits"] += skipped
        logger.info("Check run: %s", summary)
        return summary

    @transaction.atomic
    def _run_for_client(self, user, plan, monitors):
        self.credit_service.grant_plan_credits(user, plan)  # no-op if this month's credits were already added
        balance = self.credit_service.balance(user)
        affordable, spent = [], 0
        for monitor in monitors:
            cost = self.credit_service.check_cost(monitor.monitor_type)
            if spent + cost <= balance:
                affordable.append(monitor)
                spent += cost
        skipped = len(monitors) - len(affordable)
        if skipped:
            logger.warning("%s: no credits left, %d checks skipped", user.email, skipped)

        for monitor in affordable:
            self._check(monitor)
        if affordable:
            self.credit_service.spend_for_checks(user, spent, len(affordable))
        return len(affordable), skipped

    def _check(self, monitor):
        outcome = self.checker.check(monitor)
        now = timezone.now()
        self.repository.add_check_result(monitor, now, outcome)

        new_status = Monitor.Status.UP if outcome.is_up else Monitor.Status.DOWN
        incident = self.repository.get_ongoing_incident(monitor)
        if not outcome.is_up and incident is None:
            incident = self.repository.open_incident(monitor, now, outcome.error_message)
            self.alert_service.notify_in_background(incident, AlertEvent.EventType.DOWN)
            logger.warning("Monitor %s (%s) is DOWN: %s", monitor.pk, monitor.url, outcome.error_message)
        elif outcome.is_up and incident is not None:
            self.repository.resolve_incident(incident, now)
            self.alert_service.notify_in_background(incident, AlertEvent.EventType.UP)
            logger.info("Monitor %s (%s) is UP again", monitor.pk, monitor.url)
        self.repository.save_check_state(monitor, new_status, now, status_changed=new_status != monitor.status)

