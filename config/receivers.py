"""Cache listener: drops the cached entries that a billing event made stale.

Consumer 1 of the billing events (billing/events.py); the email listener (alerts/receivers.py) is independent.
Connected in config.apps.ProjectConfig.ready().
"""
from dependency_injector.wiring import Provide, inject

from billing.services import PLAN_CATALOG_CACHE_KEY, SUBSCRIPTION_CACHE_PREFIX
from config.cache import CacheService
from config.container import Container


@inject
def on_subscription_changed(sender, user, cache: CacheService = Provide[Container.cache_service], **kwargs):
    cache.remove(cache.key(SUBSCRIPTION_CACHE_PREFIX, user.pk))


@inject
def on_plan_updated(sender, cache: CacheService = Provide[Container.cache_service], **kwargs):
    """Plans appear in the catalog and inside every cached subscription."""
    cache.remove(PLAN_CATALOG_CACHE_KEY)
    cache.remove_by_prefix(SUBSCRIPTION_CACHE_PREFIX)
