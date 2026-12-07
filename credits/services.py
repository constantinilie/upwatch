"""Business logic for credits, the currency monitoring is paid with.

- every plan adds `monthly_credits` to the client's balance once per calendar month;
- every check spends CHECK_COST[monitor type] credits;
- a client can top up with a credit pack (the purchase itself is in BillingService, it issues the invoice);
- unused credits roll over to the next month.
"""
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import CHECK_COST, CreditTransaction

SECONDS_PER_MONTH = 30 * 24 * 3600
TRANSACTION_HISTORY_LIMIT = 100


def start_of_month(now=None):
    now = timezone.localtime(now or timezone.now())
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class CreditService:
    def __init__(self, repository):
        self.repository = repository

    # ---------------------------------------------------------------- Balance

    def balance(self, user):
        return self.repository.get_balance(user)

    def used_this_month(self, user):
        return self.repository.get_spent_since(user, start_of_month())

    def transaction_list(self, user):
        return self.repository.get_transactions(user, TRANSACTION_HISTORY_LIMIT)

    @staticmethod
    def check_cost(monitor_type):
        return CHECK_COST.get(monitor_type, 1)

    @classmethod
    def estimated_monthly_cost(cls, monitor_type, interval_sec):
        """What a monitor costs in a 30-day month if it runs all the time."""
        return cls.check_cost(monitor_type) * (SECONDS_PER_MONTH // max(interval_sec, 1))

    # ---------------------------------------------------------------- Credits in

    def grant_plan_credits(self, user, plan, every_time=False):
        """Adds the plan's monthly credits.

        Rule: once per calendar month (a renewal or the check engine call this), except right after a
        paid plan is bought (`every_time`), because the client has just paid for those credits.
        """
        if plan.monthly_credits == 0:
            return None
        reason = CreditTransaction.Reason.PLAN_GRANT
        if not every_time and self.repository.has_transaction_since(user, reason, start_of_month()):
            return None
        return self.repository.add_transaction(
            user, plan.monthly_credits, reason, f"Planul {plan.name} – credite lunare"
        )

    def add_pack_credits(self, user, pack, invoice):
        return self.repository.add_transaction(
            user, pack.credits, CreditTransaction.Reason.PACK_PURCHASE, pack.name, invoice=invoice
        )

    # ---------------------------------------------------------------- Credits out

    def spend_for_checks(self, user, amount, check_count):
        """Records what a run of checks cost. Rule: the balance never goes below zero."""
        if amount > self.balance(user):
            raise ValidationError("Credite insuficiente.")
        return self.repository.add_transaction(
            user, -amount, CreditTransaction.Reason.CHECKS, f"{check_count} verificări"
        )

    # ---------------------------------------------------------------- Packs (back office catalog)

    def pack_list(self):
        return self.repository.get_all_packs()

    def active_pack_list(self):
        return self.repository.get_active_packs()

    def pack_get(self, pk):
        return self.repository.get_pack_by_id(pk)

    def pack_create(self, data):
        return self.repository.add_pack(data)

    def pack_update(self, pack, data):
        return self.repository.update_pack(pack, data)

    def pack_set_active(self, pack, is_active):
        """Logical delete: an inactive pack disappears from the offer; past invoices keep pointing at it."""
        if pack.is_active == is_active:
            state = "activ" if is_active else "retras"
            raise ValidationError(f"Pachetul „{pack.name}” este deja {state}.")
        return self.repository.update_pack(pack, {"is_active": is_active})
