"""Business logic for credits, the currency monitoring is paid with.

- every plan adds `monthly_credits` to the client's balance once per calendar month;
- every check spends CHECK_COST[monitor type] credits;
- a client can top up with a credit pack (the purchase itself is in BillingService, it issues the invoice);
- unused credits roll over to the next month.
"""
import logging

from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import CHECK_COST, CreditTransaction

SECONDS_PER_MONTH = 30 * 24 * 3600
TRANSACTION_HISTORY_LIMIT = 100
ACTIVE_PACKS_CACHE_KEY = "credits:active_packs"
BALANCE_CACHE_PREFIX = "credits:balance"

logger = logging.getLogger(__name__)


def start_of_month(now=None):
    now = timezone.localtime(now or timezone.now())
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


class CreditService:
    def __init__(self, repository, cache):
        self.repository = repository
        self.cache = cache

    def _add_transaction(self, user, amount, reason, description, **fields):
        """Every ledger write goes through here, so the cached balance is always dropped."""
        transaction_ = self.repository.add_transaction(user, amount, reason, description, **fields)
        self.cache.remove(self.cache.key(BALANCE_CACHE_PREFIX, user.pk))
        # Check charges happen every round for every client: DEBUG, so they do not flood the log.
        level = logging.DEBUG if reason == CreditTransaction.Reason.CHECKS else logging.INFO
        logger.log(level, "Credits %+d for %s (%s): %s", amount, user.email, reason, description)
        return transaction_

    # ---------------------------------------------------------------- Balance

    def balance(self, user):
        """SUM over the client's whole ledger; cached because every page and every check run asks for it."""
        return self.cache.get_or_set(
            self.cache.key(BALANCE_CACHE_PREFIX, user.pk), lambda: self.repository.get_balance(user)
        )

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
        return self._add_transaction(
            user, plan.monthly_credits, reason, f"Planul {plan.name} – credite lunare"
        )

    def add_pack_credits(self, user, pack, invoice):
        return self._add_transaction(
            user, pack.credits, CreditTransaction.Reason.PACK_PURCHASE, pack.name, invoice=invoice
        )

    # ---------------------------------------------------------------- Credits out

    def spend_for_checks(self, user, amount, check_count):
        """Records what a run of checks cost. Rule: the balance never goes below zero."""
        if amount > self.balance(user):
            raise ValidationError("Credite insuficiente.")
        return self._add_transaction(
            user, -amount, CreditTransaction.Reason.CHECKS, f"{check_count} verificări"
        )

    # ---------------------------------------------------------------- Packs (back office catalog)

    def pack_list(self):
        return self.repository.get_all_packs()

    def active_pack_list(self):
        """The packs on offer; cached, a pack change in the back office clears it."""
        return self.cache.get_or_set(ACTIVE_PACKS_CACHE_KEY, lambda: list(self.repository.get_active_packs()))

    def pack_get(self, pk):
        return self.repository.get_pack_by_id(pk)

    def pack_create(self, data):
        pack = self.repository.add_pack(data)
        self.cache.remove(ACTIVE_PACKS_CACHE_KEY)
        logger.info("Credit pack created: %s (id %s)", pack.name, pack.pk)
        return pack

    def pack_update(self, pack, data):
        pack = self.repository.update_pack(pack, data)
        self.cache.remove(ACTIVE_PACKS_CACHE_KEY)
        logger.info("Credit pack updated: %s (id %s)", pack.name, pack.pk)
        return pack

    def pack_set_active(self, pack, is_active):
        """Logical delete: an inactive pack disappears from the offer; past invoices keep pointing at it."""
        if pack.is_active == is_active:
            state = "activ" if is_active else "retras"
            raise ValidationError(f"Pachetul „{pack.name}” este deja {state}.")
        return self.pack_update(pack, {"is_active": is_active})
