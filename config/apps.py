from django.apps import AppConfig


class ProjectConfig(AppConfig):
    """Project-level app: builds the dependency injection container at startup (like Application_Start)."""

    name = "config"

    def ready(self):
        # Imported here: the container imports the repositories, which need the models to be loaded.
        from .container import Container

        self.container = Container()  # wiring_config wires the api and backoffice modules
