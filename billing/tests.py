"""Billing events: each service operation publishes its event and both listeners react on their own."""
from decimal import Decimal
from unittest import mock

from django.apps import apps
from django.core import mail
from django.test import TestCase, override_settings

from accounts.models import User
from alerts.commands import SendConfirmationEmail, handle_send_confirmation_email
from config.messaging import EMAIL_QUEUE
from credits.models import CreditPack

from . import events
from .models import BillingCycle, Plan

LOCMEM_CACHE = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}


def _plan(code, price, credits=1000):
    return Plan.objects.create(
        code=code, name=code.title(), price_monthly=Decimal(price), price_yearly=Decimal(price) * 10,
        monthly_credits=credits, max_monitors=10, min_check_interval_sec=60,
        max_status_pages=1, max_alert_channels=2, log_retention_days=7,
    )


def _run_worker_now(queue, command):
    """Stands in for RabbitMQ + email_worker: handles the queued command right away."""
    assert queue == EMAIL_QUEUE and isinstance(command, SendConfirmationEmail)
    handle_send_confirmation_email(command)


@override_settings(CACHES=LOCMEM_CACHE)
class BillingEventTests(TestCase):
    def setUp(self):
        patcher = mock.patch("alerts.receivers.send_command", side_effect=_run_worker_now)
        self.send_command = patcher.start()
        self.addCleanup(patcher.stop)
        self.service = apps.get_app_config("config").container.billing_service()
        self.free, self.pro = _plan("free", "0"), _plan("pro", "9")
        self.user = User.objects.create_user(email="ana@upwatch.test", password="x")
        self.service.subscription_create(self.user, self.free, BillingCycle.MONTHLY)

    def test_subscription_change_clears_cached_subscription_and_emails_client(self):
        self.assertEqual(self.service.active_subscription_for_user(self.user).plan, self.free)  # now cached

        with self.captureOnCommitCallbacks(execute=True):
            self.service.subscription_create(self.user, self.pro, BillingCycle.MONTHLY)

        self.assertEqual(self.service.active_subscription_for_user(self.user).plan, self.pro)
        self.assertEqual([m.subject for m in mail.outbox], ["[UpWatch] Planul tău este acum Pro"])
        self.assertEqual(mail.outbox[0].to, ["ana@upwatch.test"])

    def test_credit_pack_purchase_emails_receipt(self):
        pack = CreditPack.objects.create(name="Mic", credits=5000, price=Decimal("5"))

        with self.captureOnCommitCallbacks(execute=True):
            invoice = self.service.buy_credit_pack(self.user, pack)

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(invoice.number, mail.outbox[0].subject)

    def test_plan_update_clears_catalog_and_sends_no_email(self):
        self.service.plan_catalog()  # now cached

        with self.captureOnCommitCallbacks(execute=True):
            self.service.plan_update(self.pro, {"name": "Pro Plus"})

        self.assertIn("Pro Plus", [plan["name"] for plan in self.service.plan_catalog()])
        self.assertEqual(mail.outbox, [])

    def test_listeners_run_in_priority_order_not_connect_order(self):
        calls = []
        for name, priority in [("late", 9), ("early", 0)]:
            events.connect(events.plan_updated, lambda name=name, **kw: calls.append(name), priority, f"test.{name}")
            self.addCleanup(events.disconnect, events.plan_updated, f"test.{name}")

        with self.captureOnCommitCallbacks(execute=True):
            self.service.plan_update(self.pro, {"name": "Pro Plus"})

        self.assertEqual(calls, ["early", "late"])
        uids = [uid for _, uid, _ in events._listeners[events.plan_updated]]
        self.assertEqual(uids, ["test.early", "cache.plan_updated", "test.late"])

    def test_a_failing_listener_does_not_stop_the_others(self):
        def broken(**kwargs):
            raise RuntimeError("boom")

        events.subscription_changed.connect(broken, dispatch_uid="test.broken")
        self.addCleanup(events.subscription_changed.disconnect, dispatch_uid="test.broken")
        self.service.active_subscription_for_user(self.user)  # now cached

        with self.assertLogs("billing.events", "ERROR"), self.captureOnCommitCallbacks(execute=True):
            self.service.subscription_create(self.user, self.pro, BillingCycle.MONTHLY)

        self.assertEqual(self.service.active_subscription_for_user(self.user).plan, self.pro)
        self.assertEqual(len(mail.outbox), 1)
