from django.apps import AppConfig


class BaseConfig(AppConfig):
    name = 'homesite.base'

    def ready(self):
        from homesite.base import signals  # noqa: F401 (connect signal receivers)
