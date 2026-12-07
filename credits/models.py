from django.conf import settings
from django.db import models
from django.db.models import Q

# How many credits one check costs, by monitor type (a keyword check also reads the page body).
CHECK_COST = {"http": 1, "keyword": 2, "ssl": 1}


class CreditPack(models.Model):
    """A one-time top-up a client can buy (e.g. 10 000 credits for 5 EUR).

    Packs are never deleted (invoices reference them); is_active=False hides a pack from the offer.
    """

    name = models.CharField(max_length=50)
    credits = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=8, decimal_places=2)
    currency = models.CharField(max_length=3, default="EUR")
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["sort_order", "credits"]
        constraints = [
            models.CheckConstraint(condition=Q(credits__gt=0), name="credit_pack_credits_gt_0"),
            models.CheckConstraint(condition=Q(price__gte=0), name="credit_pack_price_gte_0"),
        ]

    def __str__(self):
        return self.name


class CreditTransaction(models.Model):
    """One line in a client's credit ledger: + when credits arrive, - when checks spend them.

    The balance is the sum of all lines, so every credit can be traced back to where it came from.
    """

    class Reason(models.TextChoices):
        PLAN_GRANT = "plan_grant", "Credite incluse în plan"
        PACK_PURCHASE = "pack_purchase", "Pachet de credite"
        CHECKS = "checks", "Verificări"
        ADJUSTMENT = "adjustment", "Ajustare"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="credit_transactions")
    amount = models.IntegerField()
    reason = models.CharField(max_length=20, choices=Reason.choices)
    description = models.CharField(max_length=200, blank=True)
    invoice = models.ForeignKey(
        "billing.Invoice", on_delete=models.PROTECT, null=True, blank=True, related_name="credit_transactions"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        indexes = [models.Index(fields=["user", "created_at"])]
        constraints = [models.CheckConstraint(condition=~Q(amount=0), name="credit_transaction_amount_not_0")]

    def __str__(self):
        return f"{self.user} {self.amount:+d} ({self.get_reason_display()})"
