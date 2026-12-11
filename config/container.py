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
from alerts.repository import AlertRepository
from alerts.services import AlertService
from audit.repository import AuditRepository
from audit.services import AuditService
from config.cache import CacheService
from billing.repository import BillingRepository
from billing.services import BillingService
from credits.repository import CreditRepository
from credits.services import CreditService
from monitoring.repository import MonitorRepository
from monitoring.checker import HttpChecker
from monitoring.services import CheckService, MonitorService
from statuspages.repository import StatusPageRepository
from statuspages.services import StatusPageService


class Container(containers.DeclarativeContainer):
    # The modules whose @inject functions receive dependencies (like RegisterApiControllers).
    wiring_config = containers.WiringConfiguration(
        packages=["api", "backoffice", "monitoring.management"], modules=["config.receivers"]
    )

    # Data access layer
    account_repository = providers.Singleton(AccountRepository)
    alert_repository = providers.Singleton(AlertRepository)
    audit_repository = providers.Singleton(AuditRepository)
    billing_repository = providers.Singleton(BillingRepository)
    credit_repository = providers.Singleton(CreditRepository)
    monitor_repository = providers.Singleton(MonitorRepository)
    status_page_repository = providers.Singleton(StatusPageRepository)
    http_checker = providers.Singleton(HttpChecker)
    cache_service = providers.Singleton(CacheService)  # one cache for the whole process

    # Business layer
    credit_service = providers.Factory(CreditService, repository=credit_repository, cache=cache_service)
    billing_service = providers.Factory(
        BillingService,
        repository=billing_repository,
        credit_service=credit_service,
        monitor_repository=monitor_repository,
        cache=cache_service,
    )
    account_service = providers.Factory(AccountService, repository=account_repository, billing_service=billing_service)
    audit_service = providers.Factory(AuditService, repository=audit_repository)
    alert_service = providers.Factory(
        AlertService, repository=alert_repository, billing_service=billing_service, monitor_repository=monitor_repository
    )
    monitor_service = providers.Factory(
        MonitorService, repository=monitor_repository, billing_service=billing_service, alert_service=alert_service
    )
    status_page_service = providers.Factory(StatusPageService, repository=status_page_repository)
    check_service = providers.Factory(
        CheckService,
        repository=monitor_repository,
        checker=http_checker,
        billing_service=billing_service,
        credit_service=credit_service,
        alert_service=alert_service,
    )
