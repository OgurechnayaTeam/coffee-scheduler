import os
import re
import secrets
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from scheduling.management.demo_data import STAFF, seed_accounts, seed_schedule
from scheduling.models import User


class Command(BaseCommand):
    help = "Create a standalone demo schedule in the configured test database."
    requires_migrations_checks = True

    def add_arguments(self, parser):
        parser.add_argument("--date", type=date.fromisoformat, help="Demo day (YYYY-MM-DD, default today)")
        parser.add_argument("--prefix", default="demo", help="Login prefix, e.g. demo_manager")

    def handle(self, *args, **options):
        prefix = options["prefix"]
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,32}", prefix):
            raise CommandError("Use 1–32 letters (A–Z), digits, underscores or hyphens for --prefix.")
        day = options["date"] or timezone.localdate()
        logins = [f"{prefix}_{key}" for key, *_ in STAFF]
        configured = os.getenv("DEMO_PASSWORD")
        password = configured or secrets.token_urlsafe(12)

        with transaction.atomic():
            existing = User.objects.filter(login__in=logins).count()
            if existing == len(logins):
                self.stdout.write("All logins already exist. No changes made. Use another --prefix for new data.")
                return
            if existing:
                raise CommandError("Some logins already exist. No changes made. Choose another --prefix.")

            staff = seed_accounts(prefix, password, day)
            count = seed_schedule(staff, day)

        self.stdout.write(self.style.SUCCESS(f"Created 2 cafés, {len(staff)} users and {count} shifts around {day}."))
        for user in staff.values():
            self.stdout.write(f"{user.login} — {user} ({user.get_role_display()})")
        if configured:
            self.stdout.write("Sign in with DEMO_PASSWORD.")
        else:
            self.stdout.write(f"Generated demo password for these accounts: {password}")
