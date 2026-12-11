"""Email listener: tells the client by email about changes to their subscription and purchases.

Consumer 2 of the billing events (billing/events.py); the cache listener (config/receivers.py) is independent.
The mail goes out on another thread, so a slow mail server never holds up the request.
Connected in alerts.apps.AlertsConfig.ready().
"""
import logging
import threading

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def _send_in_background(to, subject, text):
    def send():
        try:
            send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [to], fail_silently=False)
            logger.info("Email sent to %s: %s", to, subject)
        except Exception:
            logger.exception("Email to %s could not be sent: %s", to, subject)

    # Not a daemon thread: a one-off command that exits right after still gets the mail out.
    threading.Thread(target=send, name="upwatch-email").start()


def on_subscription_changed(sender, user, subscription, action, **kwargs):
    plan = subscription.plan
    if action == "canceled":
        subject = f"[UpWatch] Abonamentul {plan.name} a fost anulat"
        text = (
            f"Abonamentul tău {plan.name} a fost anulat. Monitoarele nu mai sunt verificate "
            f"până alegi un plan nou: {settings.FRONTEND_URL}/plans"
        )
    else:
        cycle = subscription.get_billing_cycle_display().lower()
        subject = f"[UpWatch] Planul tău este acum {plan.name}"
        text = (
            f"Abonamentul tău este acum {plan.name} ({cycle}).\n"
            f"Credite incluse lunar: {plan.monthly_credits}. Monitoare: cel mult {plan.max_monitors}, "
            f"verificate la minim {plan.min_check_interval_sec} secunde.\n"
            f"Panoul tău: {settings.FRONTEND_URL}/monitors"
        )
    _send_in_background(user.email, subject, text)


def on_credit_pack_bought(sender, user, pack, invoice, **kwargs):
    subject = f"[UpWatch] Chitanță {invoice.number}: {pack.name}"
    text = (
        f"Ai cumpărat pachetul {pack.name}: {pack.credits} credite, {invoice.amount} {invoice.currency}.\n"
        f"Factura: {invoice.number} (plătită). Creditele au fost adăugate în sold.\n"
        f"Istoricul creditelor: {settings.FRONTEND_URL}/credits"
    )
    _send_in_background(user.email, subject, text)
