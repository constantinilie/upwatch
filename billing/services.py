"""Business logic for billing. Data access goes through the injected BillingRepository."""
import logging
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from monitoring.models import Monitor
from monitoring.services import FEATURE_FOR_TYPE

from . import events
from .models import BillingCycle, Invoice, Subscription

logger = logging.getLogger(__name__)

DEFAULT_PLAN_CODE = "free"
PLAN_CATALOG_CACHE_KEY = "billing:plan_catalog"
SUBSCRIPTION_CACHE_PREFIX = "billing:active_subscription"
PERIOD_LENGTH = {BillingCycle.MONTHLY: timedelta(days=30), BillingCycle.YEARLY: timedelta(days=365)}


class BillingService:
    def __init__(self, repository, credit_service, monitor_repository, cache):
        self.repository = repository
        self.credit_service = credit_service
        self.monitor_repository = monitor_repository  # for the downgrade rule (monitor count)
        self.cache = cache

    # ---------------------------------------------------------------- Plan

    def plan_list(self):
        return self.repository.get_all_plans()

    def plan_get(self, pk):
        return self.repository.get_plan_by_id(pk)

    def plan_create(self, data):
        plan = self.repository.add_plan(data)
        events.publish(events.plan_updated, BillingService, plan=plan)
        logger.info("Plan created: %s (id %s)", plan.code, plan.pk)
        return plan

    def plan_update(self, plan, data):
        """Rule: a plan with active subscriptions cannot be deactivated (clients would be left on a plan no longer offered)."""
        if plan.is_active and not data.get("is_active", True):
            active = self.repository.count_active_subscriptions_for_plan(plan)
            if active:
                raise ValidationError(
                    f"Planul nu poate fi dezactivat: are {active} abonamente active.", code="plan_in_use"
                )
        plan = self.repository.update_plan(plan, data)
        events.publish(events.plan_updated, BillingService, plan=plan)
        logger.info("Plan updated: %s (id %s)", plan.code, plan.pk)
        return plan

    def plan_has_feature(self, plan, code):
        return self.repository.plan_has_feature(plan, code)

    def active_plan_list(self):
        return self.repository.get_active_plans()

    def active_plan_get(self, pk):
        return self.repository.get_active_plan_by_id(pk)

    def plan_catalog(self):
        """The offer shown to clients: active plans with prices, credits, limits and features.

        Cached for 10 minutes (every client page asks for it, but it changes only when staff edit the
        catalog); plan and feature edits publish plan_updated and every instance clears it (config/receivers.py).
        """
        return self.cache.get_or_set(PLAN_CATALOG_CACHE_KEY, self._load_plan_catalog)

    def _load_plan_catalog(self):
        return [
            {
                "id": plan.pk,
                "code": plan.code,
                "name": plan.name,
                "description": plan.description,
                "price_monthly": str(plan.price_monthly),
                "price_yearly": str(plan.price_yearly),
                "currency": plan.currency,
                "monthly_credits": plan.monthly_credits,
                "max_monitors": plan.max_monitors,
                "min_check_interval_sec": plan.min_check_interval_sec,
                "features": [{"code": f.code, "name": f.name} for f in plan.features.all()],
            }
            for plan in self.repository.get_active_plans()
        ]

    def default_plan(self):
        """The plan every new client starts on (Free). None if it was deleted or deactivated."""
        return self.repository.get_active_plan_by_code(DEFAULT_PLAN_CODE)

    # ---------------------------------------------------------------- Feature

    def feature_list(self):
        return self.repository.get_all_features()

    def feature_get(self, pk):
        return self.repository.get_feature_by_id(pk)

    def feature_create(self, data):
        feature = self.repository.add_feature(data)
        logger.info("Feature created: %s (id %s)", feature.code, feature.pk)
        return feature

    def feature_update(self, feature, data):
        feature = self.repository.update_feature(feature, data)
        events.publish(events.plan_updated, BillingService, plan=None)  # feature names appear in the cached catalog
        logger.info("Feature updated: %s (id %s)", feature.code, feature.pk)
        return feature

    # ---------------------------------------------------------------- Subscription

    def subscription_list(self, status=None):
        return self.repository.get_all_subscriptions(status)

    def subscription_get(self, pk):
        return self.repository.get_subscription_by_id(pk)

    def subscription_list_for_user(self, user):
        return self.repository.get_subscriptions_for_user(user)

    def active_subscription_for_user(self, user):
        """The client's active subscription (with the plan), or None. Cached: almost every request asks for it."""
        return self.cache.get_or_set(
            self.cache.key(SUBSCRIPTION_CACHE_PREFIX, user.pk),
            lambda: self.repository.get_active_subscription_for_user(user),
        )

    def subscription_status_counts(self):
        return self.repository.count_subscriptions_by_status()

    @staticmethod
    def period_end_for(plan, billing_cycle, start):
        """End of the period: the free plan never expires, a paid one lasts a month or a year."""
        if plan.is_free:
            return None
        return start + PERIOD_LENGTH[billing_cycle]

    @transaction.atomic
    def subscription_create(self, user, plan, billing_cycle, start_date=None):
        """Assigns a plan to a client.

        Rules: a client has at most one active subscription, so the old one is cancelled;
        the exact same subscription is not created again; the period follows the billing cycle.
        A paid plan issues a (simulated, already paid) invoice and adds the plan's credits right away;
        the Free plan adds its credits at most once per calendar month.
        Downgrade rules: a client cannot move to a plan that allows fewer monitors than they already have;
        monitors the new plan does not allow are paused or slowed down (see _fit_monitors_to_plan).
        """
        start = timezone.now()
        if start_date and start_date != timezone.localdate():
            start = timezone.make_aware(datetime.combine(start_date, time.min))

        monitor_count = self.monitor_repository.count_by_user(user)
        if monitor_count > plan.max_monitors:
            logger.warning(
                "Downgrade blocked: %s has %d monitors, plan %s allows %d",
                user.email, monitor_count, plan.code, plan.max_monitors,
            )
            raise ValidationError(
                f"Planul {plan.name} permite cel mult {plan.max_monitors} monitoare, iar clientul are {monitor_count}. "
                f"Șterge {monitor_count - plan.max_monitors} monitoare înainte de schimbarea planului."
            )

        current = self.repository.get_active_subscription_for_user(user)
        if current:
            if current.plan_id == plan.pk and current.billing_cycle == billing_cycle:
                raise ValidationError(
                    f"Clientul are deja abonamentul activ {plan.name} ({current.get_billing_cycle_display()})."
                )
            self.repository.update_subscription(
                current, status=Subscription.Status.CANCELED, canceled_at=timezone.now()
            )

        subscription = self.repository.add_subscription(
            user=user,
            plan=plan,
            billing_cycle=billing_cycle,
            status=Subscription.Status.ACTIVE,
            current_period_start=start,
            current_period_end=self.period_end_for(plan, billing_cycle, start),
        )
        if not plan.is_free:
            self._issue_paid_invoice(
                user,
                plan.price_for(billing_cycle),
                plan.currency,
                subscription=subscription,
                billing_cycle=billing_cycle,
                period_start=subscription.current_period_start,
                period_end=subscription.current_period_end,
            )
        self.credit_service.grant_plan_credits(user, plan, every_time=not plan.is_free)
        self._fit_monitors_to_plan(user, plan)
        events.publish(events.subscription_changed, BillingService, user=user, subscription=subscription, action="created")
        logger.info(
            "Subscription %s: %s -> %s (%s)",
            subscription.pk, user.email, plan.code, billing_cycle,
        )
        return subscription

    def _fit_monitors_to_plan(self, user, plan):
        """Downgrade rule: monitor types the new plan does not include are paused (kept, not deleted, so an
        upgrade can resume them), and intervals below the plan's minimum are raised to that minimum."""
        missing_types = [
            monitor_type for monitor_type, feature in FEATURE_FOR_TYPE.items()
            if not self.repository.plan_has_feature(plan, feature)
        ]
        for monitor in self.monitor_repository.get_active_by_user_and_types(user, missing_types):
            self.monitor_repository.update(monitor, {"is_active": False, "status": Monitor.Status.PAUSED})
            logger.info("Monitor %s paused: plan %s does not include %s monitors", monitor.pk, plan.code, monitor.monitor_type)
        for monitor in self.monitor_repository.get_by_user_with_interval_below(user, plan.min_check_interval_sec):
            self.monitor_repository.update(monitor, {"interval_sec": plan.min_check_interval_sec})
            logger.info("Monitor %s interval raised to %ss for plan %s", monitor.pk, plan.min_check_interval_sec, plan.code)

    def _issue_paid_invoice(self, user, amount, currency, **fields):
        """Payments are simulated: the invoice is issued already paid, with a test card."""
        now = timezone.now()
        return self.repository.add_invoice(
            user=user, amount=amount, currency=currency, status=Invoice.Status.PAID,
            card_last4="4242", issued_at=now, paid_at=now, **fields,
        )

    @transaction.atomic
    def buy_credit_pack(self, user, pack):
        """A client buys a credit pack: one paid invoice + the pack's credits in the ledger."""
        if not pack.is_active:
            raise ValidationError("Pachetul de credite nu mai este disponibil.")
        invoice = self._issue_paid_invoice(user, pack.price, pack.currency, credit_pack=pack)
        self.credit_service.add_pack_credits(user, pack, invoice)
        events.publish(events.credit_pack_bought, BillingService, user=user, pack=pack, invoice=invoice)
        logger.info("Credit pack bought: %s by %s, invoice %s", pack.name, user.email, invoice.number)
        return invoice

    def subscription_cancel(self, subscription):
        if subscription.status != Subscription.Status.ACTIVE:
            raise ValidationError("Doar un abonament activ poate fi anulat.")
        subscription = self.repository.update_subscription(
            subscription, status=Subscription.Status.CANCELED, canceled_at=timezone.now()
        )
        events.publish(
            events.subscription_changed, BillingService, user=subscription.user, subscription=subscription, action="canceled"
        )
        logger.info("Subscription %s canceled (%s)", subscription.pk, subscription.user.email)
        return subscription

    # ---------------------------------------------------------------- Invoice

    def invoice_list(self, status=None, search=None):
        if status not in Invoice.Status.values:
            status = None
        return self.repository.get_all_invoices(status, (search or "").strip() or None)

    def invoice_list_for_user(self, user):
        return self.repository.get_invoices_for_user(user)

    def invoice_get(self, pk):
        return self.repository.get_invoice_by_id(pk)

    def invoice_status_counts(self):
        return self.repository.count_invoices_by_status()

    def invoice_mark_paid(self, invoice):
        """The (simulated) payment was confirmed. A paid invoice never changes again."""
        if invoice.status == Invoice.Status.PAID:
            raise ValidationError(f"Factura {invoice.number} este deja plătită.")
        invoice = self.repository.update_invoice(invoice, status=Invoice.Status.PAID, paid_at=timezone.now())
        logger.info("Invoice %s marked paid", invoice.number)
        return invoice

    def invoice_mark_failed(self, invoice):
        """The payment failed. Only a pending invoice can be marked."""
        if invoice.status != Invoice.Status.PENDING:
            raise ValidationError(
                f"Doar o factură în așteptare poate fi marcată ca eșuată "
                f"({invoice.number} este {invoice.get_status_display().lower()})."
            )
        invoice = self.repository.update_invoice(invoice, status=Invoice.Status.FAILED, paid_at=None)
        logger.warning("Invoice %s marked failed", invoice.number)
        return invoice

    # ---------------------------------------------------------------- Dashboard

    def active_subscription_count(self):
        return self.repository.count_active_subscriptions()

    def monthly_recurring_revenue(self):
        """MRR: monthly revenue from active subscriptions (yearly ones count with 1/12 of the price)."""
        total = Decimal("0")
        for subscription in self.repository.get_active_subscriptions():
            if subscription.billing_cycle == BillingCycle.YEARLY:
                total += subscription.plan.price_yearly / 12
            else:
                total += subscription.plan.price_monthly
        return total.quantize(Decimal("0.01"))
