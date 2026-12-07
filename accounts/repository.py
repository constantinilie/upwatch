"""Data access layer for User. The only place that queries User through the ORM."""
from django.db.models import Count, Prefetch, Q

from billing.models import Subscription

from .models import User


class AccountRepository:
    def _clients_with_details(self):
        """Clients (non-staff), with their monitor count and the active subscription preloaded.

        prefetch_related: a client has several subscriptions; only the active one is kept in `active_subscriptions`.
        """
        active = Subscription.objects.filter(status=Subscription.Status.ACTIVE).select_related("plan")
        return (
            User.objects.filter(is_staff=False)
            # soft-deleted monitors are not counted
            .annotate(monitor_count=Count("monitors", filter=Q(monitors__is_deleted=False), distinct=True))
            .prefetch_related(Prefetch("subscriptions", queryset=active, to_attr="active_subscriptions"))
        )

    def get_clients(self, search=None, is_active=None):
        clients = self._clients_with_details()
        if search:
            clients = clients.filter(
                Q(email__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search)
            )
        if is_active is not None:
            clients = clients.filter(is_active=is_active)
        return clients.order_by("email")

    def get_client_by_id(self, pk):
        return self._clients_with_details().filter(pk=pk).first()

    def set_active(self, user, is_active):
        user.is_active = is_active
        user.save(update_fields=["is_active"])
        return user

    def count_clients(self):
        """Number of clients (users who are not staff)."""
        return User.objects.filter(is_staff=False).count()

    def get_all_clients(self):
        """All clients (non-staff), for select lists where deactivated ones matter too."""
        return User.objects.filter(is_staff=False).order_by("email")

    def get_active_clients(self):
        """Active clients (non-staff), for select lists."""
        return User.objects.filter(is_staff=False, is_active=True).order_by("email")

    def email_exists(self, email):
        """Case-insensitive check, so ana@x.ro and Ana@x.ro cannot both be registered."""
        return User.objects.filter(email__iexact=email).exists()

    def add_client(self, email, password, **fields):
        """Creates a client account (non-staff); create_user hashes the password."""
        return User.objects.create_user(email=email, password=password, **fields)
