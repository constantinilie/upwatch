"""Data access layer for credits (CreditPack, CreditTransaction). The only place that queries them through the ORM."""
from django.db.models import Sum

from .models import CreditPack, CreditTransaction


class CreditRepository:
    # ---------------------------------------------------------------- Ledger

    def get_balance(self, user):
        return CreditTransaction.objects.filter(user=user).aggregate(total=Sum("amount"))["total"] or 0

    def get_spent_since(self, user, since):
        """Credits spent (as a positive number) since a moment, e.g. the start of the month."""
        spent = CreditTransaction.objects.filter(user=user, amount__lt=0, created_at__gte=since).aggregate(
            total=Sum("amount")
        )["total"]
        return -(spent or 0)

    def get_transactions(self, user, limit):
        return CreditTransaction.objects.filter(user=user).select_related("invoice")[:limit]

    def has_transaction_since(self, user, reason, since):
        return CreditTransaction.objects.filter(user=user, reason=reason, created_at__gte=since).exists()

    def add_transaction(self, user, amount, reason, description="", invoice=None):
        return CreditTransaction.objects.create(
            user=user, amount=amount, reason=reason, description=description, invoice=invoice
        )

    # ---------------------------------------------------------------- Packs

    def get_all_packs(self):
        return CreditPack.objects.order_by("sort_order", "credits")

    def get_active_packs(self):
        return CreditPack.objects.filter(is_active=True).order_by("sort_order", "credits")

    def get_pack_by_id(self, pk):
        return CreditPack.objects.filter(pk=pk).first()

    def add_pack(self, data):
        return CreditPack.objects.create(**data)

    def update_pack(self, pack, data):
        for field, value in data.items():
            setattr(pack, field, value)
        pack.save()
        return pack
