"""Commands for the email worker (Lab 13). A command asks for something to be done, so its name is imperative;
an event (billing/events.py) says what already happened, so its name is in the past tense.
"""
from dataclasses import dataclass

from django.conf import settings
from django.core.mail import send_mail


@dataclass
class SendConfirmationEmail:
    email: str
    subject: str
    text: str


def handle_send_confirmation_email(command):
    """Run by email_worker for each message; raises on failure, so the worker rejects the message."""
    send_mail(command.subject, command.text, settings.DEFAULT_FROM_EMAIL, [command.email], fail_silently=False)
