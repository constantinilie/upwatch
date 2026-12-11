"""Delivers one alert message on one channel. No database access, no business rules.

Every function raises on failure; AlertService records the error on the AlertEvent.
"""
import json
import urllib.request

from django.conf import settings
from django.core.mail import send_mail

from monitoring.checker import SSL_CONTEXT

from .models import AlertChannel

TIMEOUT_SEC = 10


def send(channel, subject, text, payload):
    """Email gets subject + text; Discord and Slack get the text in the field each one reads;
    a generic webhook gets the full JSON payload (with the text in both fields, so a chat webhook works too)."""
    if channel.channel_type == AlertChannel.Type.EMAIL:
        send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [channel.target], fail_silently=False)
    elif channel.channel_type == AlertChannel.Type.DISCORD:
        _post_json(channel.target, {"content": text})
    elif channel.channel_type == AlertChannel.Type.SLACK:
        _post_json(channel.target, {"text": text})
    else:
        _post_json(channel.target, {**payload, "text": text, "content": text})


def _post_json(url, body):
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"Content-Type": "application/json", "User-Agent": "UpWatch/1.0 (+alerts)"},
    )
    # HTTPError (4xx / 5xx) is raised by urlopen, so a rejected webhook counts as a failed send.
    urllib.request.urlopen(request, timeout=TIMEOUT_SEC, context=SSL_CONTEXT).close()
