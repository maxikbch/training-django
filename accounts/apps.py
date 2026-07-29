from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        # Registra el signal que provisiona empresa/cuenta/partida al crear
        # un usuario (import con efecto colateral: conecta los receivers).
        from . import signals  # noqa: F401
