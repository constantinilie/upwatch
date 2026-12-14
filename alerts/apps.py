from django.apps import AppConfig


class AlertsConfig(AppConfig):
    name = 'alerts'

    def ready(self):
        # Email listener for the billing events (consumer 2; the RabbitMQ forwarder that clears the caches is in config.apps).
        from billing import events

        from . import receivers

        events.connect(events.subscription_changed, receivers.on_subscription_changed, 2, "email.subscription_changed")
        events.connect(events.credit_pack_bought, receivers.on_credit_pack_bought, 2, "email.credit_pack_bought")
