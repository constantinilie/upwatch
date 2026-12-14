"""The check run survives a bad monitor or a failing client, and timeouts stay short."""
from decimal import Decimal
from unittest.mock import patch

from django.apps import apps
from django.test import TestCase, override_settings

from accounts.models import User
from api.monitors.serializers import MonitorSerializer
from billing.models import BillingCycle, Plan

from .checker import HttpChecker
from .models import Monitor

LOCMEM_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


class CheckerTests(TestCase):
    def test_non_ascii_header_is_a_down_result_not_a_crash(self):
        monitor = Monitor(url="http://127.0.0.1:9/", request_headers={"X-Name": "ș"}, timeout_sec=1)
        outcome = HttpChecker().check(monitor)
        self.assertFalse(outcome.is_up)
        self.assertTrue(outcome.error_message)

    def test_api_refuses_non_ascii_header_and_long_timeout(self):
        serializer = MonitorSerializer(data={
            "name": "x", "url": "https://example.com", "interval_sec": 300,
            "timeout_sec": 31, "request_headers": {"X-Name": "ș"},
        })
        self.assertFalse(serializer.is_valid())
        self.assertEqual(set(serializer.errors), {"timeout_sec", "request_headers"})


@override_settings(CACHES=LOCMEM_CACHE)
class CheckRunTests(TestCase):
    def test_one_failing_client_does_not_stop_the_others(self):
        container = apps.get_app_config("config").container
        plan = Plan.objects.create(
            code="free", name="Free", price_monthly=Decimal(0), price_yearly=Decimal(0), monthly_credits=1000,
            max_monitors=10, min_check_interval_sec=60, max_status_pages=1, max_alert_channels=2, log_retention_days=7,
        )
        for email in ("a@upwatch.test", "b@upwatch.test"):
            user = User.objects.create_user(email=email, password="x")
            container.billing_service().subscription_create(user, plan, BillingCycle.MONTHLY)
            Monitor.objects.create(user=user, name="m", url="https://example.com", interval_sec=300)

        service = container.check_service()
        with patch.object(service, "_run_for_client", side_effect=[RuntimeError("boom"), (1, 0)]), \
                self.assertLogs("monitoring.services", "ERROR"):
            summary = service.run_due_checks()
        self.assertEqual(summary["checked"], 1)
