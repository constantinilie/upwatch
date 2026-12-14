import os
import sys

from django.apps import AppConfig
from django.conf import settings


class ProjectConfig(AppConfig):
    """Project-level app: builds the dependency injection container at startup (like Application_Start)."""

    name = "config"

    def ready(self):
        # Imported here: the container imports the repositories, which need the models to be loaded.
        from .container import Container

        self.container = Container()  # wiring_config wires the api and backoffice modules

        # Cache listener for the billing events (consumer 1; the email listener is in alerts.apps).
        from billing import events

        from . import receivers

        # Priority 1: the cache is cleared before the email (priority 2) goes out.
        events.connect(events.subscription_changed, receivers.on_subscription_changed, 1, "cache.subscription_changed")
        events.connect(events.plan_updated, receivers.on_plan_updated, 1, "cache.plan_updated")

        # The check engine starts with the server, so monitors are checked without a second command.
        from monitoring.scheduler import is_serving_process, start_in_background

        if settings.RUN_CHECKS_WITH_SERVER and is_serving_process(sys.argv, os.environ):
            start_in_background(self.container.check_service(), settings.CHECK_INTERVAL_SEC)
