"""Billing events: each service operation publishes its event and both listeners react on their own."""
import threading
from decimal import Decimal

from django.apps import apps
from django.core import mail
from django.test import TestCase, override_settings

from accounts.models import User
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


def _wait_for_emails():
    """The email listener sends on its own thread."""
    for thread in threading.enumerate():
        if thread.name == "upwatch-email":
            thread.join(5)


@override_settings(CACHES=LOCMEM_CACHE)
class BillingEventTests(TestCase):
    def setUp(self):
        self.service = apps.get_app_config("config").container.billing_service()
        self.free, self.pro = _plan("free", "0"), _plan("pro", "9")
        self.user = User.objects.create_user(email="ana@upwatch.test", password="x")
        self.service.subscription_create(self.user, self.free, BillingCycle.MONTHLY)

    def test_subscription_change_clears_cached_subscription_and_emails_client(self):
        self.assertEqual(self.service.active_subscription_for_user(self.user).plan, self.free)  # now cached

        with self.captureOnCommitCallbacks(execute=True):
            self.service.subscription_create(self.user, self.pro, BillingCycle.MONTHLY)
        _wait_for_emails()

        self.assertEqual(self.service.active_subscription_for_user(self.user).plan, self.pro)
        self.assertEqual([m.subject for m in mail.outbox], ["[UpWatch] Planul tău este acum Pro"])
        self.assertEqual(mail.outbox[0].to, ["ana@upwatch.test"])

    def test_credit_pack_purchase_emails_receipt(self):
        pack = CreditPack.objects.create(name="Mic", credits=5000, price=Decimal("5"))

        with self.captureOnCommitCallbacks(execute=True):
            invoice = self.service.buy_credit_pack(self.user, pack)
        _wait_for_emails()

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(invoice.number, mail.outbox[0].subject)

    def test_plan_update_clears_catalog_and_sends_no_email(self):
        self.service.plan_catalog()  # now cached

        with self.captureOnCommitCallbacks(execute=True):
            self.service.plan_update(self.pro, {"name": "Pro Plus"})
        _wait_for_emails()

        self.assertIn("Pro Plus", [plan["name"] for plan in self.service.plan_catalog()])
        self.assertEqual(mail.outbox, [])

    def test_a_failing_listener_does_not_stop_the_others(self):
        def broken(**kwargs):
            raise RuntimeError("boom")

        events.subscription_changed.connect(broken, dispatch_uid="test.broken")
        self.addCleanup(events.subscription_changed.disconnect, dispatch_uid="test.broken")
        self.service.active_subscription_for_user(self.user)  # now cached

        with self.assertLogs("billing.events", "ERROR"), self.captureOnCommitCallbacks(execute=True):
            self.service.subscription_create(self.user, self.pro, BillingCycle.MONTHLY)
        _wait_for_emails()

        self.assertEqual(self.service.active_subscription_for_user(self.user).plan, self.pro)
        self.assertEqual(len(mail.outbox), 1)
