"""Data access layer for alerts: the only place that queries AlertChannel and AlertEvent through the ORM."""
from .models import AlertChannel, AlertEvent


class AlertRepository:
    # ---------------------------------------------------------------- AlertChannel

    def get_channels_for_user(self, user):
        return AlertChannel.objects.filter(user=user).order_by("name")

    def get_channel_for_user(self, pk, user):
        return AlertChannel.objects.filter(pk=pk, user=user).first()

    def count_channels_for_user(self, user):
        return AlertChannel.objects.filter(user=user).count()

    def add_channel(self, user, data):
        return AlertChannel.objects.create(user=user, **data)

    def delete_channel(self, channel):
        channel.delete()

    def get_active_channels_for_monitor(self, monitor):
        return list(monitor.alert_channels.filter(is_active=True))

    def set_monitor_channels(self, monitor, channels):
        monitor.alert_channels.set(channels)

    def add_channel_to_monitors(self, channel, monitors):
        channel.monitors.add(*monitors)

    # ---------------------------------------------------------------- AlertEvent

    def add_event(self, incident, channel, event_type, status, error_message=""):
        return AlertEvent.objects.create(
            incident=incident, alert_channel=channel, event_type=event_type, status=status,
            error_message=error_message[:500],
        )
