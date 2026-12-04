import os

from django.contrib.auth import get_user_model
from django.core.management import BaseCommand, CommandError, call_command
from django.db import IntegrityError, transaction


def enabled(name, default):
    value = os.getenv(name, default).strip().lower()
    if value in ("1", "true", "yes", "on"):
        return True
    if value in ("0", "false", "no", "off"):
        return False
    raise CommandError(f"{name} must be a boolean (for example, 1 or 0).")


class Command(BaseCommand):
    help = "Apply pending migrations and provision the configured administrator."

    def handle(self, *args, **options):
        password = os.getenv("DJANGO_SUPERUSER_PASSWORD")
        migrate = enabled("DJANGO_AUTO_MIGRATE", "1")
        create_admin = enabled("DJANGO_CREATE_SUPERUSER", "1" if password else "0")
        login = os.getenv("DJANGO_SUPERUSER_LOGIN", "admin").strip()
        if create_admin and (not login or len(login) > 50):
            raise CommandError("DJANGO_SUPERUSER_LOGIN must contain 1 to 50 characters.")

        if migrate:
            try:
                call_command("migrate", interactive=False)
            except Exception as exc:
                raise CommandError(
                    f"Database migration failed. Startup stopped. {exc}\n"
                    "Resolve the reported cause and restart to resume pending migrations."
                ) from exc
        if not create_admin:
            return

        users = get_user_model().objects
        existing = users.filter(login=login).first()
        if existing is None:
            if not password:
                raise CommandError("Set DJANGO_SUPERUSER_PASSWORD to provision the administrator.")
            try:
                with transaction.atomic():
                    users.create_superuser(login=login, password=password)
                self.stdout.write("Created bootstrap administrator.")
                return
            except IntegrityError:
                existing = users.filter(login=login).first()
                if existing is None:
                    raise
        if not existing.is_superuser:
            raise CommandError("The configured login belongs to a non-superuser.")
