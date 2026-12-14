"""Serializers for Monitor."""
from rest_framework import serializers

from credits.services import CreditService
from monitoring.models import CheckResult, Incident, Monitor

MAX_REQUEST_HEADERS = 20
MAX_TIMEOUT_SEC = 30  # checks run one after another, so one slow monitor delays everyone's checks


class MonitorSummarySerializer(serializers.ModelSerializer):
    """The model returned by Get and Get(id): a monitor summary, mapped automatically from Monitor.

    ModelSerializer generates the fields that keep their model name by itself (id, name, url, status,
    last_checked_at); only the ones that differ from the table are declared here.
    """

    type = serializers.CharField(source="monitor_type")
    is_paused = serializers.SerializerMethodField()
    incident_count = serializers.IntegerField(read_only=True)  # annotation from the repository
    estimated_monthly_credits = serializers.SerializerMethodField()
    alert_channel_ids = serializers.SerializerMethodField()
    # Only in the list (the view passes context["recent"]); the detail page uses /history/ instead.
    recent_checks = serializers.SerializerMethodField()
    avg_response_ms = serializers.SerializerMethodField()

    class Meta:
        model = Monitor
        # keyword / http_method / interval_sec let the client's edit form prefill from Get(id)
        fields = [
            "id", "name", "url", "type", "keyword", "http_method", "interval_sec",
            "status", "is_paused", "last_checked_at", "incident_count", "estimated_monthly_credits",
            "alert_channel_ids", "recent_checks", "avg_response_ms",
        ]

    def _recent(self, monitor):
        return self.context.get("recent", {}).get(monitor.pk, {"checks": [], "avg_response_ms": None})

    def get_recent_checks(self, monitor):
        return [
            {"checked_at": c["checked_at"], "is_up": c["is_up"], "response_time_ms": c["response_time_ms"]}
            for c in self._recent(monitor)["checks"]
        ]

    def get_avg_response_ms(self, monitor):
        return self._recent(monitor)["avg_response_ms"]

    def get_alert_channel_ids(self, monitor):
        return [channel.pk for channel in monitor.alert_channels.all()]  # prefetched by the repository

    def get_is_paused(self, monitor):
        return not monitor.is_active

    def get_estimated_monthly_credits(self, monitor):
        return CreditService.estimated_monthly_cost(monitor.monitor_type, monitor.interval_sec)


class CheckResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = CheckResult
        fields = ["id", "checked_at", "is_up", "status_code", "response_time_ms", "error_message"]


class IncidentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Incident
        fields = ["id", "status", "cause", "started_at", "resolved_at", "duration_sec"]


class MonitorHistorySerializer(serializers.Serializer):
    """Response of GET /monitors/<id>/history/ (MonitorService.monitor_history)."""

    uptime_24h = serializers.FloatField(allow_null=True)
    avg_response_ms_24h = serializers.IntegerField(allow_null=True)
    checks = CheckResultSerializer(many=True)
    incidents = IncidentSerializer(many=True)


class MonitorSerializer(serializers.ModelSerializer):
    """One serializer for both input and output.

    - editable fields (name, url, monitor_type, ...) are read from the body on POST / PUT and appear in the response;
    - read_only fields (status, is_active, incident_count, ...) appear only in the response;
    - the owner is not exposed: it is always the client from the token (request.user).

    Only the shape of the data is validated here; the client's plan limits are checked in monitoring/services.py.
    """

    monitor_type_label = serializers.CharField(source="get_monitor_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    incident_count = serializers.IntegerField(read_only=True)  # annotation from the repository
    # The channels that get this monitor's alerts; omitted on create = all of the client's channels,
    # omitted on update = unchanged. Ownership is checked in AlertService.
    alert_channel_ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, max_length=100, write_only=True
    )

    class Meta:
        model = Monitor
        fields = [
            "id",
            "name",
            "url",
            "monitor_type",
            "monitor_type_label",
            "keyword",
            "http_method",
            "expected_status_code",
            "request_headers",
            "alert_channel_ids",
            "interval_sec",
            "timeout_sec",
            "is_active",
            "status",
            "status_label",
            "incident_count",
            "last_checked_at",
            "last_status_change_at",
            "created_at",
            "updated_at",
        ]
        # pausing / resuming also changes the monitor status, so is_active is not edited directly
        read_only_fields = [
            "is_active", "status", "last_checked_at", "last_status_change_at", "created_at", "updated_at",
        ]
        extra_kwargs = {"timeout_sec": {"min_value": 1, "max_value": MAX_TIMEOUT_SEC}}

    def to_representation(self, monitor):
        data = super().to_representation(monitor)
        data["alert_channel_ids"] = [channel.pk for channel in monitor.alert_channels.all()]
        return data

    def validate_request_headers(self, headers):
        """Extra headers sent with every check (e.g. Authorization for a private health endpoint): text → text."""
        if not isinstance(headers, dict):
            raise serializers.ValidationError('Trebuie să fie un obiect JSON: {"Nume": "valoare"}.')
        if len(headers) > MAX_REQUEST_HEADERS:
            raise serializers.ValidationError(f"Cel mult {MAX_REQUEST_HEADERS} headere.")
        for name, value in headers.items():
            # HTTP headers are ASCII: "ș" in a value used to crash the check instead of being refused here
            if not isinstance(value, str) or not name.strip() or not (name + value).isascii() or any(c in name + value for c in "\r\n"):
                raise serializers.ValidationError(f"Headerul „{name}” nu este valid.")
        return headers

    def validate(self, attrs):
        # fields missing from the body come from the existing monitor (PUT) or from the model defaults (POST)
        def value(field):
            if field in attrs:
                return attrs[field]
            if self.instance is not None:
                return getattr(self.instance, field)
            return Monitor._meta.get_field(field).get_default()

        errors = {}
        if value("monitor_type") == Monitor.Type.KEYWORD and not value("keyword"):
            errors["keyword"] = "Completează keyword-ul pentru un monitor de tip Keyword."
        if value("timeout_sec") >= value("interval_sec"):
            errors["timeout_sec"] = "Timeout-ul trebuie să fie mai mic decât intervalul de verificare."
        if errors:
            raise serializers.ValidationError(errors)
        return attrs
