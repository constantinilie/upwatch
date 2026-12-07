"""Business logic for billing. Data access goes through repository.py."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from . import repository
from .models import BillingCycle, Invoice, Subscription

DEFAULT_PLAN_CODE = "free"
PERIOD_LENGTH = {BillingCycle.MONTHLY: timedelta(days=30), BillingCycle.YEARLY: timedelta(days=365)}


# ---------------------------------------------------------------- Plan

def plan_list():
    return repository.get_all_plans()


def plan_get(pk):
    return repository.get_plan_by_id(pk)


def plan_create(data):
    return repository.add_plan(data)


def plan_update(plan, data):
    """Rule: a plan with active subscriptions cannot be deactivated (clients would be left on a plan no longer offered)."""
    if plan.is_active and not data.get("is_active", True):
        active = repository.count_active_subscriptions_for_plan(plan)
        if active:
            raise ValidationError(
                f"Planul nu poate fi dezactivat: are {active} abonamente active.", code="plan_in_use"
            )
    return repository.update_plan(plan, data)


# ---------------------------------------------------------------- Feature

def feature_list():
    return repository.get_all_features()


def feature_get(pk):
    return repository.get_feature_by_id(pk)


def feature_create(data):
    return repository.add_feature(data)


def feature_update(feature, data):
    return repository.update_feature(feature, data)


def active_plan_list():
    return repository.get_active_plans()


def default_plan():
    """The plan every new client starts on (Free). None if it was deleted or deactivated."""
    return repository.get_active_plan_by_code(DEFAULT_PLAN_CODE)


# ---------------------------------------------------------------- Subscription

def subscription_list(status=None):
    return repository.get_all_subscriptions(status)


def subscription_get(pk):
    return repository.get_subscription_by_id(pk)


def subscription_list_for_user(user):
    return repository.get_subscriptions_for_user(user)


def active_subscription_for_user(user):
    """The client's active subscription (with the plan), or None."""
    return repository.get_active_subscription_for_user(user)


def invoice_list_for_user(user):
    return repository.get_invoices_for_user(user)


def subscription_status_counts():
    return repository.count_subscriptions_by_status()


def period_end_for(plan, billing_cycle, start):
    """End of the period: the free plan never expires, a paid one lasts a month or a year."""
    if plan.is_free:
        return None
    return start + PERIOD_LENGTH[billing_cycle]


@transaction.atomic
def subscription_create(user, plan, billing_cycle, start_date=None):
    """Assigns a plan to a client.

    Rules: a client has at most one active subscription, so the old one is cancelled;
    the exact same subscription is not created again; the period follows the billing cycle.
    """
    start = timezone.now()
    if start_date and start_date != timezone.localdate():
        start = timezone.make_aware(datetime.combine(start_date, time.min))

    current = repository.get_active_subscription_for_user(user)
    if current:
        if current.plan_id == plan.pk and current.billing_cycle == billing_cycle:
            raise ValidationError(f"Clientul are deja abonamentul activ {plan.name} ({current.get_billing_cycle_display()}).")
        repository.update_subscription(current, status=Subscription.Status.CANCELED, canceled_at=timezone.now())

    return repository.add_subscription(
        user=user,
        plan=plan,
        billing_cycle=billing_cycle,
        status=Subscription.Status.ACTIVE,
        current_period_start=start,
        current_period_end=period_end_for(plan, billing_cycle, start),
    )


def subscription_cancel(subscription):
    if subscription.status != Subscription.Status.ACTIVE:
        raise ValidationError("Doar un abonament activ poate fi anulat.")
    return repository.update_subscription(subscription, status=Subscription.Status.CANCELED, canceled_at=timezone.now())


# ---------------------------------------------------------------- Invoice

def invoice_list(status=None, search=None):
    if status not in Invoice.Status.values:
        status = None
    return repository.get_all_invoices(status, (search or "").strip() or None)


def invoice_get(pk):
    return repository.get_invoice_by_id(pk)


def invoice_status_counts():
    return repository.count_invoices_by_status()


def invoice_mark_paid(invoice):
    """The (simulated) payment was confirmed. A paid invoice never changes again."""
    if invoice.status == Invoice.Status.PAID:
        raise ValidationError(f"Factura {invoice.number} este deja plătită.")
    return repository.update_invoice(invoice, status=Invoice.Status.PAID, paid_at=timezone.now())


def invoice_mark_failed(invoice):
    """The payment failed. Only a pending invoice can be marked."""
    if invoice.status != Invoice.Status.PENDING:
        raise ValidationError(f"Doar o factură în așteptare poate fi marcată ca eșuată ({invoice.number} este {invoice.get_status_display().lower()}).")
    return repository.update_invoice(invoice, status=Invoice.Status.FAILED, paid_at=None)


# ---------------------------------------------------------------- Dashboard

def active_subscription_count():
    return repository.count_active_subscriptions()


def monthly_recurring_revenue():
    """MRR: monthly revenue from active subscriptions (yearly ones count with 1/12 of the price)."""
    total = Decimal("0")
    for subscription in repository.get_active_subscriptions():
        if subscription.billing_cycle == BillingCycle.YEARLY:
            total += subscription.plan.price_yearly / 12
        else:
            total += subscription.plan.price_monthly
    return total.quantize(Decimal("0.01"))
