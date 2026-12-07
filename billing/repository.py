"""Data access layer for billing (Plan, Feature, Subscription, Invoice).

The only place that queries the billing models through the ORM. No business rules.
"""
from django.db import transaction
from django.db.models import Count, Q

from .models import Feature, Invoice, Plan, Subscription

_ACTIVE = Q(subscriptions__status=Subscription.Status.ACTIVE)


class BillingRepository:
    # ---------------------------------------------------------------- Plan

    def _plans_with_details(self):
        """Plans with their features (prefetch: a plan has several) and their active subscription count."""
        return Plan.objects.prefetch_related("features").annotate(
            active_subscription_count=Count("subscriptions", filter=_ACTIVE)
        )

    def get_all_plans(self):
        return self._plans_with_details().order_by("sort_order", "name")

    def get_plan_by_id(self, pk):
        return self._plans_with_details().filter(pk=pk).first()

    def count_active_subscriptions_for_plan(self, plan):
        return Subscription.objects.filter(plan=plan, status=Subscription.Status.ACTIVE).count()

    @transaction.atomic
    def add_plan(self, data):
        """Adds a plan; `features` are saved in the PlanFeature link table."""
        data = dict(data)
        features = data.pop("features", [])
        plan = Plan.objects.create(**data)
        plan.features.set(features)
        return plan

    @transaction.atomic
    def update_plan(self, plan, data):
        data = dict(data)
        features = data.pop("features", None)
        for field, value in data.items():
            setattr(plan, field, value)
        plan.save()
        if features is not None:
            plan.features.set(features)
        return plan

    def plan_has_feature(self, plan, code):
        return plan.features.filter(code=code).exists()

    def get_active_plan_by_code(self, code):
        return Plan.objects.filter(code=code, is_active=True).first()

    def get_active_plans(self):
        return Plan.objects.filter(is_active=True).prefetch_related("features").order_by("sort_order", "name")

    def get_active_plan_by_id(self, pk):
        return Plan.objects.filter(pk=pk, is_active=True).first()

    # ---------------------------------------------------------------- Feature

    def get_all_features(self):
        """Features, with the plans that include them."""
        return Feature.objects.prefetch_related("plans").order_by("code")

    def get_feature_by_id(self, pk):
        return Feature.objects.filter(pk=pk).first()

    def add_feature(self, data):
        return Feature.objects.create(**data)

    def update_feature(self, feature, data):
        for field, value in data.items():
            setattr(feature, field, value)
        feature.save()
        return feature

    # ---------------------------------------------------------------- Subscription

    def get_all_subscriptions(self, status=None):
        """Subscriptions, with the client and the plan (select_related: each subscription has one user and one plan)."""
        subscriptions = Subscription.objects.select_related("user", "plan").order_by("-created_at")
        if status:
            subscriptions = subscriptions.filter(status=status)
        return subscriptions

    def get_subscription_by_id(self, pk):
        return Subscription.objects.select_related("user", "plan").filter(pk=pk).first()

    def get_subscriptions_for_user(self, user):
        return Subscription.objects.select_related("plan").filter(user=user).order_by("-created_at")

    def get_active_subscription_for_user(self, user):
        return (
            Subscription.objects.select_related("plan").filter(user=user, status=Subscription.Status.ACTIVE).first()
        )

    def count_subscriptions_by_status(self):
        """{status: count} for the list filters."""
        rows = Subscription.objects.values("status").annotate(total=Count("id"))
        return {row["status"]: row["total"] for row in rows}

    def add_subscription(self, **fields):
        return Subscription.objects.create(**fields)

    def update_subscription(self, subscription, **fields):
        for field, value in fields.items():
            setattr(subscription, field, value)
        subscription.save(update_fields=list(fields))
        return subscription

    def count_active_subscriptions(self):
        return Subscription.objects.filter(status=Subscription.Status.ACTIVE).count()

    def get_active_subscriptions(self):
        """Active subscriptions, with the plan loaded (select_related: each subscription has one plan)."""
        return Subscription.objects.filter(status=Subscription.Status.ACTIVE).select_related("plan")

    # ---------------------------------------------------------------- Invoice

    def get_all_invoices(self, status=None, search=None):
        """Invoices, with the client and the subscription plan (select_related on the FKs)."""
        invoices = Invoice.objects.select_related("user", "subscription__plan", "credit_pack").order_by("-issued_at")
        if status:
            invoices = invoices.filter(status=status)
        if search:
            invoices = invoices.filter(Q(number__icontains=search) | Q(user__email__icontains=search))
        return invoices

    def get_invoice_by_id(self, pk):
        return Invoice.objects.select_related("user", "subscription__plan", "credit_pack").filter(pk=pk).first()

    def add_invoice(self, **fields):
        """Issues an invoice numbered INV-<year>-<6-digit sequence>, continuing the year's last number."""
        year = fields["issued_at"].year
        last = Invoice.objects.filter(number__startswith=f"INV-{year}-").order_by("-number").first()
        sequence = int(last.number.rsplit("-", 1)[1]) + 1 if last else 1
        return Invoice.objects.create(number=f"INV-{year}-{sequence:06d}", **fields)

    def get_invoices_for_user(self, user):
        return Invoice.objects.filter(user=user).order_by("-issued_at")

    def count_invoices_by_status(self):
        rows = Invoice.objects.values("status").annotate(total=Count("id"))
        return {row["status"]: row["total"] for row in rows}

    def update_invoice(self, invoice, **fields):
        for field, value in fields.items():
            setattr(invoice, field, value)
        invoice.save(update_fields=list(fields))
        return invoice
