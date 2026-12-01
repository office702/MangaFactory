from django.core.management.base import BaseCommand

from studio.services.seed import seed_defaults


class Command(BaseCommand):
    help = "Create default style presets, layout, the 开腹肝胆手术 topic type and draft assets (idempotent)."

    def handle(self, *args, **opts):
        stats = seed_defaults()
        self.stdout.write(self.style.SUCCESS(f"seeded: {stats}"))
