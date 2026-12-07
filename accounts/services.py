"""Business logic for User. Data access goes through the injected AccountRepository."""
import logging

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.db import transaction

from billing.models import BillingCycle

logger = logging.getLogger(__name__)


class AccountService:
    STATUS_FILTERS = {"active": True, "inactive": False}

    def __init__(self, repository, billing_service):
        self.repository = repository
        self.billing_service = billing_service

    def client_list(self, search=None, status=None):
        """Clients, with search by email / name and an active / inactive filter."""
        return self.repository.get_clients(
            search=(search or "").strip() or None, is_active=self.STATUS_FILTERS.get(status)
        )

    def client_get(self, pk):
        return self.repository.get_client_by_id(pk)

    def client_set_active(self, user, is_active):
        """Activates / deactivates a client account. An inactive account can no longer log in.

        Rule: the back office manages only clients, not staff accounts.
        """
        if user.is_staff:
            raise ValidationError("Conturile de staff nu se gestionează de aici.")
        user = self.repository.set_active(user, is_active)
        logger.info("Client %s %s", user.email, "activated" if is_active else "deactivated")
        return user

    def client_count(self):
        return self.repository.count_clients()

    def all_client_list(self):
        return self.repository.get_all_clients()

    def active_client_list(self):
        return self.repository.get_active_clients()

    @transaction.atomic
    def client_register(self, email, password, first_name="", last_name=""):
        """Self-service sign-up: creates the client and puts them on the Free plan.

        Rules: the email must not be taken (case-insensitive); the account and the subscription
        are created in one transaction, so a failure never leaves a client without a plan.
        """
        if self.repository.email_exists(email):
            logger.info("Registration refused, email already used: %s", email)
            raise ValidationError({"email": "Există deja un cont cu acest email."})

        plan = self.billing_service.default_plan()
        if plan is None:
            logger.critical("Registration impossible: the default plan '%s' is missing or inactive", "free")
            raise ImproperlyConfigured("The default plan is missing or inactive; clients cannot register.")

        user = self.repository.add_client(email, password, first_name=first_name, last_name=last_name)
        self.billing_service.subscription_create(user, plan, BillingCycle.MONTHLY)
        logger.info("Client registered: %s (id %s)", user.email, user.pk)
        return user
