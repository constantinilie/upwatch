"""Events published by BillingService (decoupled communication through Django signals).

The service only announces what happened; it does not know who listens. Listeners are connected with
connect() in their own app's ready(), each with a priority: the RabbitMQ forwarder (0) in config/receivers.py,
the email listener (2) in alerts/receivers.py.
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


# Listeners connected through connect(), per signal: [(priority, dispatch_uid, receiver)], lowest priority first.
_listeners = {}


def connect(signal, receiver, priority, dispatch_uid):
    """Like signal.connect, but listeners run in ascending priority (the lab's ExecutionPriority).

    Django runs receivers in connect order, so all of this signal's listeners are reconnected sorted.
    """
    entries = [e for e in _listeners.get(signal, []) if e[1] != dispatch_uid] + [(priority, dispatch_uid, receiver)]
    entries.sort(key=lambda e: e[0])
    _listeners[signal] = entries
    for _, uid, _ in entries:
        signal.disconnect(dispatch_uid=uid)
    for _, uid, listener in entries:
        signal.connect(listener, dispatch_uid=uid)


def disconnect(signal, dispatch_uid):
    _listeners[signal] = [e for e in _listeners.get(signal, []) if e[1] != dispatch_uid]
    signal.disconnect(dispatch_uid=dispatch_uid)


def publish(signal, sender, **payload):
    """Sends the event after the current transaction commits, so listeners never see a rolled-back change.

    send_robust: a failing listener is logged and the others still run.
    """
    def send():
        for receiver, result in signal.send_robust(sender=sender, **payload):
            if isinstance(result, Exception):
                logger.error("Listener %s failed", receiver.__qualname__, exc_info=result)

    transaction.on_commit(send)
