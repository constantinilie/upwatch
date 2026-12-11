"""Events published by BillingService (decoupled communication through Django signals).

The service only announces what happened; it does not know who listens. Listeners are connected in
their own app's ready(): the cache listener in config/receivers.py, the email listener in alerts/receivers.py.
"""
import logging

from django.db import transaction
from django.dispatch import Signal

logger = logging.getLogger(__name__)

# A client's subscription was created or canceled. Sent with: user, subscription, action ("created" | "canceled").
subscription_changed = Signal()

# A client bought a credit pack. Sent with: user, pack, invoice.
credit_pack_bought = Signal()

# Staff changed the plan catalog (a plan or a feature). Sent with: plan (None for a feature edit).
plan_updated = Signal()


def publish(signal, sender, **payload):
    """Sends the event after the current transaction commits, so listeners never see a rolled-back change.

    send_robust: a failing listener is logged and the others still run.
    """
    def send():
        for receiver, result in signal.send_robust(sender=sender, **payload):
            if isinstance(result, Exception):
                logger.error("Listener %s failed", receiver.__qualname__, exc_info=result)

    transaction.on_commit(send)
