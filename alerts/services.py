"""Business logic for alerts: the client's channels and the messages sent when a monitor goes down / up."""
import logging
import threading

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator, validate_email
from django.db import close_old_connections, transaction
from django.utils import timezone

from . import senders
from .models import AlertChannel, AlertEvent

logger = logging.getLogger(__name__)

WEBHOOK_FEATURE = "webhook_alerts"
# What a pasted URL must start with, so a wrong paste is refused instead of alerts silently never arriving.
TARGET_PREFIXES = {
    AlertChannel.Type.DISCORD: ("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/"),
    AlertChannel.Type.SLACK: ("https://hooks.slack.com/",),
}


def _format_time(value):
    return timezone.localtime(value).strftime("%d.%m.%Y %H:%M")


def _describe(error):
    """A readable delivery error: "HTTP 404" for a rejected webhook, the reason for a network error."""
    code = getattr(error, "code", None)
    if isinstance(code, int):
        return f"HTTP {code}"
    return str(getattr(error, "reason", None) or error) or error.__class__.__name__


def _format_duration(seconds):
    if seconds < 60:
        return f"{seconds} s"
    hours, minutes = divmod(seconds // 60, 60)
    return f"{hours} h {minutes} min" if hours else f"{minutes} min"


class AlertService:
    def __init__(self, repository, billing_service, monitor_repository):
        self.repository = repository
        self.billing_service = billing_service
        self.monitor_repository = monitor_repository  # a new channel is linked to the client's monitors

    # ---------------------------------------------------------------- Channels

    def channel_list(self, user):
        return self.repository.get_channels_for_user(user)

    def channel_get(self, pk, user):
        """One of the client's channels, or None (also when it belongs to another client)."""
        return self.repository.get_channel_for_user(pk, user)

    @transaction.atomic
    def channel_create(self, user, data):
        """Rules: at most plan.max_alert_channels channels; Discord / Slack / webhook need the plan's
        webhook_alerts feature; the target must match the type. The new channel is linked to all of the
        client's monitors, so it starts receiving alerts right away (the client can unlink it per monitor)."""
        plan = self._plan(user)
        if self.repository.count_channels_for_user(user) >= plan.max_alert_channels:
            raise ValidationError(
                f"Planul {plan.name} permite cel mult {plan.max_alert_channels} canale de alertă. Alege un plan superior."
            )
        channel_type = data["channel_type"]
        if channel_type != AlertChannel.Type.EMAIL and not self.billing_service.plan_has_feature(plan, WEBHOOK_FEATURE):
            raise ValidationError(
                {"channel_type": f"Planul {plan.name} trimite alerte doar pe email. Discord, Slack și webhook cer planul Pro."}
            )
        data = {**data, "target": self._clean_target(channel_type, data["target"])}
        channel = self.repository.add_channel(user, data)
        self.repository.add_channel_to_monitors(channel, self.monitor_repository.get_by_user(user))
        logger.info("Alert channel created: %s (%s) for %s", channel.name, channel.channel_type, user.email)
        return channel

    def channel_delete(self, channel):
        self.repository.delete_channel(channel)
        logger.info("Alert channel deleted: %s (%s)", channel.name, channel.channel_type)

    def channel_test(self, channel):
        """Sends a test message now, so the client knows the address / URL works before an outage."""
        text = f"✅ UpWatch: canalul „{channel.name}” funcționează. Aici vei primi alertele monitoarelor tale."
        try:
            senders.send(channel, "✅ [UpWatch] Test canal de alertă", text, {"event": "test"})
        except Exception as error:
            logger.warning("Test alert failed on channel %s: %s", channel.pk, _describe(error))
            raise ValidationError(f"Mesajul de test nu a putut fi trimis: {_describe(error)}")

    def channels_for_monitor(self, user, channel_ids):
        """The channels a client picked for a monitor; every id must be one of their own channels."""
        channels = {channel.pk: channel for channel in self.repository.get_channels_for_user(user)}
        unknown = [pk for pk in channel_ids if pk not in channels]
        if unknown:
            raise ValidationError({"alert_channel_ids": "Unul dintre canalele alese nu există."})
        return [channels[pk] for pk in channel_ids]

    def set_monitor_channels(self, monitor, channels):
        self.repository.set_monitor_channels(monitor, channels)

    def _plan(self, user):
        subscription = self.billing_service.active_subscription_for_user(user)
        if subscription is None:
            raise ValidationError("Nu ai un abonament activ.")
        return subscription.plan

    @staticmethod
    def _clean_target(channel_type, target):
        target = target.strip()
        if channel_type == AlertChannel.Type.EMAIL:
            try:
                validate_email(target)
            except ValidationError:
                raise ValidationError({"target": "Introdu o adresă de email validă."})
            return target.lower()
        try:
            URLValidator(schemes=["http", "https"])(target)
        except ValidationError:
            raise ValidationError({"target": "Introdu un URL valid."})
        prefixes = TARGET_PREFIXES.get(channel_type)
        if prefixes and not target.startswith(prefixes):
            label = AlertChannel.Type(channel_type).label
            raise ValidationError({"target": f"Un URL de webhook {label} începe cu {prefixes[0]}"})
        return target

    # ---------------------------------------------------------------- Sending

    def notify_in_background(self, incident, event_type):
        """Sends the alerts after the check's transaction commits, on another thread, so a slow mail server
        or webhook never holds up the checks. Not a daemon thread: a one-off run_checks waits for it."""
        def start():
            threading.Thread(target=self._notify_and_close, args=(incident, event_type), name="upwatch-alerts").start()

        transaction.on_commit(start)

    def _notify_and_close(self, incident, event_type):
        try:
            self.notify(incident, event_type)
        except Exception:
            logger.exception("Alerts for incident %s could not be sent", incident.pk)
        finally:
            close_old_connections()

    def notify(self, incident, event_type):
        """One message per active channel of the monitor; every attempt is recorded as an AlertEvent."""
        monitor = incident.monitor
        channels = self.repository.get_active_channels_for_monitor(monitor)
        if not channels:
            return []
        subscription = self.billing_service.active_subscription_for_user(monitor.user)
        can_use_webhooks = subscription is not None and self.billing_service.plan_has_feature(
            subscription.plan, WEBHOOK_FEATURE
        )
        subject, text, payload = self._message(incident, event_type)
        events = []
        for channel in channels:
            if channel.channel_type != AlertChannel.Type.EMAIL and not can_use_webhooks:
                status, error = AlertEvent.Status.FAILED, "Planul curent trimite alerte doar pe email."
            else:
                try:
                    senders.send(channel, subject, text, payload)
                    status, error = AlertEvent.Status.SENT, ""
                except Exception as exc:
                    status, error = AlertEvent.Status.FAILED, _describe(exc)
            if status == AlertEvent.Status.FAILED:
                logger.warning("Alert %s for monitor %s failed on channel %s: %s", event_type, monitor.pk, channel.pk, error)
            else:
                logger.info("Alert %s for monitor %s sent on channel %s", event_type, monitor.pk, channel.pk)
            events.append(self.repository.add_event(incident, channel, event_type, status, error))
        return events

    @staticmethod
    def _message(incident, event_type):
        monitor = incident.monitor
        link = f"{settings.FRONTEND_URL}/monitors/{monitor.pk}"
        if event_type == AlertEvent.EventType.DOWN:
            subject = f"🔴 [UpWatch] {monitor.name} este DOWN"
            text = (
                f"🔴 {monitor.name} ({monitor.url}) este DOWN: {incident.cause}\n"
                f"Început: {_format_time(incident.started_at)}\nDetalii: {link}"
            )
        else:
            duration = _format_duration(incident.duration_sec or 0)
            subject = f"🟢 [UpWatch] {monitor.name} funcționează din nou"
            text = (
                f"🟢 {monitor.name} ({monitor.url}) funcționează din nou după {duration} "
                f"({_format_time(incident.started_at)} – {_format_time(incident.resolved_at)}).\n"
                f"Cauza: {incident.cause}\nDetalii: {link}"
            )
        payload = {
            "event": event_type,
            "monitor": {"id": monitor.pk, "name": monitor.name, "url": monitor.url},
            "incident": {
                "id": incident.pk,
                "cause": incident.cause,
                "started_at": incident.started_at.isoformat(),
                "resolved_at": incident.resolved_at.isoformat() if incident.resolved_at else None,
            },
        }
        return subject, text, payload
