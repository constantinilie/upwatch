from django.apps import AppConfig


class AlertsConfig(AppConfig):
    name = 'alerts'

    def ready(self):
        # Email listener for the billing events (consumer 2; the cache listener is in config.apps).
        from billing import events

        from . import receivers

        events.subscription_changed.connect(receivers.on_subscription_changed, dispatch_uid="email.subscription_changed")
        events.credit_pack_bought.connect(receivers.on_credit_pack_bought, dispatch_uid="email.credit_pack_bought")
