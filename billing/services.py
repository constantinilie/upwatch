"""Business logic for billing. Data access goes through the injected BillingRepository."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import BillingCycle, Invoice, Subscription

DEFAULT_PLAN_CODE = "free"
PERIOD_LENGTH = {BillingCycle.MONTHLY: timedelta(days=30), BillingCycle.YEARLY: timedelta(days=365)}


class BillingService:
    def __init__(self, repository):
        self.repository = repository

    # ---------------------------------------------------------------- Plan

    def plan_list(self):
        return self.repository.get_all_plans()

    def plan_get(self, pk):
        return self.repository.get_plan_by_id(pk)

    def plan_create(self, data):
        return self.repository.add_plan(data)

    def plan_update(self, plan, data):
        """Rule: a plan with active subscriptions cannot be deactivated (clients would be left on a plan no longer offered)."""
        if plan.is_active and not data.get("is_active", True):
            active = self.repository.count_active_subscriptions_for_plan(plan)
            if active:
                raise ValidationError(
                    f"Planul nu poate fi dezactivat: are {active} abonamente active.", code="plan_in_use"
                )
        return self.repository.update_plan(plan, data)

    def active_plan_list(self):
        return self.repository.get_active_plans()

    def default_plan(self):
        """The plan every new client starts on (Free). None if it was deleted or deactivated."""
        return self.repository.get_active_plan_by_code(DEFAULT_PLAN_CODE)

    # ---------------------------------------------------------------- Feature

    def feature_list(self):
        return self.repository.get_all_features()

    def feature_get(self, pk):
        return self.repository.get_feature_by_id(pk)

    def feature_create(self, data):
        return self.repository.add_feature(data)

    def feature_update(self, feature, data):
        return self.repository.update_feature(feature, data)

    # ---------------------------------------------------------------- Subscription

    def subscription_list(self, status=None):
        return self.repository.get_all_subscriptions(status)

    def subscription_get(self, pk):
        return self.repository.get_subscription_by_id(pk)

    def subscription_list_for_user(self, user):
        return self.repository.get_subscriptions_for_user(user)

    def active_subscription_for_user(self, user):
        """The client's active subscription (with the plan), or None."""
        return self.repository.get_active_subscription_for_user(user)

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
        """
        start = timezone.now()
        if start_date and start_date != timezone.localdate():
            start = timezone.make_aware(datetime.combine(start_date, time.min))

        current = self.repository.get_active_subscription_for_user(user)
        if current:
            if current.plan_id == plan.pk and current.billing_cycle == billing_cycle:
                raise ValidationError(
                    f"Clientul are deja abonamentul activ {plan.name} ({current.get_billing_cycle_display()})."
                )
            self.repository.update_subscription(
                current, status=Subscription.Status.CANCELED, canceled_at=timezone.now()
            )

        return self.repository.add_subscription(
            user=user,
            plan=plan,
            billing_cycle=billing_cycle,
            status=Subscription.Status.ACTIVE,
            current_period_start=start,
            current_period_end=self.period_end_for(plan, billing_cycle, start),
        )

    def subscription_cancel(self, subscription):
        if subscription.status != Subscription.Status.ACTIVE:
            raise ValidationError("Doar un abonament activ poate fi anulat.")
        return self.repository.update_subscription(
            subscription, status=Subscription.Status.CANCELED, canceled_at=timezone.now()
        )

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
        return self.repository.update_invoice(invoice, status=Invoice.Status.PAID, paid_at=timezone.now())

    def invoice_mark_failed(self, invoice):
        """The payment failed. Only a pending invoice can be marked."""
        if invoice.status != Invoice.Status.PENDING:
            raise ValidationError(
                f"Doar o factură în așteptare poate fi marcată ca eșuată "
                f"({invoice.number} este {invoice.get_status_display().lower()})."
            )
        return self.repository.update_invoice(invoice, status=Invoice.Status.FAILED, paid_at=None)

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
