"""Cache invalidation across server instances (Lab 13, exercise 3).

Consumer 1 of the billing events (billing/events.py, priority 0): the forwarders send the event to the RabbitMQ
fanout exchange. Every instance subscribes at startup (config.apps) and apply_event clears its own cache, so an
instance never serves a subscription or plan catalog that another instance changed.
The email listener (alerts/receivers.py) is independent. Connected in config.apps.ProjectConfig.ready().
"""
import logging

from dependency_injector.wiring import Provide, inject

from billing.services import PLAN_CATALOG_CACHE_KEY, SUBSCRIPTION_CACHE_PREFIX
from config.cache import CacheService
from config.container import Container
from config.messaging import publish_event

logger = logging.getLogger(__name__)


def forward_subscription_changed(sender, user, **kwargs):
    _forward({"event": "subscription_changed", "user_id": user.pk})


def forward_plan_updated(sender, **kwargs):
    _forward({"event": "plan_updated"})


def _forward(event):
    try:
        publish_event(event)
    except Exception:
        # Without the broker no instance hears about it: this one, at least, must not serve the old data.
        logger.exception("Could not send %s to RabbitMQ, clearing this instance's cache only", event["event"])
        apply_event(event)


@inject
def apply_event(event, cache: CacheService = Provide[Container.cache_service]):
    """Runs in every instance for every event received from the exchange."""
    if event["event"] == "subscription_changed":
        cache.remove(cache.key(SUBSCRIPTION_CACHE_PREFIX, event["user_id"]))
    elif event["event"] == "plan_updated":
        # Plans appear in the catalog and inside every cached subscription.
        cache.remove(PLAN_CATALOG_CACHE_KEY)
        cache.remove_by_prefix(SUBSCRIPTION_CACHE_PREFIX)
    else:
        logger.warning("Unknown event: %s", event)
        return
    logger.info("Cache cleared for event %s", event)


def clear_after_subscribe():
    """Events sent while this instance was not subscribed were missed: drop everything they could have cleared."""
    apply_event({"event": "plan_updated"})
