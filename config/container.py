"""Dependency injection container (like the Autofac ContainerConfigurer from the lab).

Every repository and service is registered here once; controllers, forms and serializers ask for
a service with `Provide[Container.<name>]` instead of importing it, and each service gets its
repository (and the services it needs) through its constructor.

Lifetimes:
- Singleton: one shared instance for the whole process (repositories hold no state).
- Factory: a new instance every time it is injected (transient), used for services.
"""
from dependency_injector import containers, providers

from accounts.repository import AccountRepository
from accounts.services import AccountService
from audit.repository import AuditRepository
from audit.services import AuditService
from billing.repository import BillingRepository
from billing.services import BillingService
from monitoring.repository import MonitorRepository
from monitoring.services import MonitorService
from statuspages.repository import StatusPageRepository
from statuspages.services import StatusPageService


class Container(containers.DeclarativeContainer):
    # The modules whose @inject functions receive dependencies (like RegisterApiControllers).
    wiring_config = containers.WiringConfiguration(packages=["api", "backoffice"])

    # Data access layer
    account_repository = providers.Singleton(AccountRepository)
    audit_repository = providers.Singleton(AuditRepository)
    billing_repository = providers.Singleton(BillingRepository)
    monitor_repository = providers.Singleton(MonitorRepository)
    status_page_repository = providers.Singleton(StatusPageRepository)

    # Business layer
    billing_service = providers.Factory(BillingService, repository=billing_repository)
    account_service = providers.Factory(AccountService, repository=account_repository, billing_service=billing_service)
    audit_service = providers.Factory(AuditService, repository=audit_repository)
    monitor_service = providers.Factory(MonitorService, repository=monitor_repository, billing_service=billing_service)
    status_page_service = providers.Factory(StatusPageService, repository=status_page_repository)
