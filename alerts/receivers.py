"""Email listener: tells the client by email about changes to their subscription and purchases.

Consumer 2 of the billing events (billing/events.py); the RabbitMQ forwarder (config/receivers.py) is independent.
It does not send the mail itself: it puts a SendConfirmationEmail command on the RabbitMQ queue and the
email_worker process sends it, so a slow mail server never holds up the request.
Connected in alerts.apps.AlertsConfig.ready().
"""
from django.conf import settings

from config.messaging import EMAIL_QUEUE, send_command

from .commands import SendConfirmationEmail


def _queue_email(to, subject, text):
    send_command(EMAIL_QUEUE, SendConfirmationEmail(email=to, subject=subject, text=text))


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
    _queue_email(user.email, subject, text)


def on_credit_pack_bought(sender, user, pack, invoice, **kwargs):
    subject = f"[UpWatch] Chitanță {invoice.number}: {pack.name}"
    text = (
        f"Ai cumpărat pachetul {pack.name}: {pack.credits} credite, {invoice.amount} {invoice.currency}.\n"
        f"Factura: {invoice.number} (plătită). Creditele au fost adăugate în sold.\n"
        f"Istoricul creditelor: {settings.FRONTEND_URL}/credits"
    )
    _queue_email(user.email, subject, text)
