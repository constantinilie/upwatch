import os
import sys
import threading

from django.apps import AppConfig
from django.conf import settings


class ProjectConfig(AppConfig):
    """Project-level app: builds the dependency injection container at startup (like Application_Start)."""

    name = "config"

    def ready(self):
        # Imported here: the container imports the repositories, which need the models to be loaded.
        from .container import Container

        self.container = Container()  # wiring_config wires the api and backoffice modules

        # Consumer 1 of the billing events: forwards them to RabbitMQ (the email listener is in alerts.apps).
        from billing import events

        from . import receivers

        # Priority 0: the caches are cleared before the email (priority 2) goes out.
        events.connect(events.subscription_changed, receivers.forward_subscription_changed, 0, "broker.subscription_changed")
        events.connect(events.plan_updated, receivers.forward_plan_updated, 0, "broker.plan_updated")

        from monitoring.scheduler import is_serving_process, start_in_background

        if is_serving_process(sys.argv, os.environ):
            # Every server instance listens to the fanout exchange and clears its own cache.
            from .messaging import subscribe_events

            threading.Thread(
                target=subscribe_events, args=(receivers.apply_event, receivers.clear_after_subscribe),
                name="upwatch-events", daemon=True,
            ).start()

            # The check engine starts with the server, so monitors are checked without a second command.
            if settings.RUN_CHECKS_WITH_SERVER:
                start_in_background(self.container.check_service(), settings.CHECK_INTERVAL_SEC)
