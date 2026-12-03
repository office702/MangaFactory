from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from studio.services.cardimport import import_case_card, load_card
from studio.services.importer import import_game_images
from studio.services.seed import seed_defaults


class Command(BaseCommand):
    help = "Import a case card (病例卡 JSON). Optionally pull the case's existing game pictures into the library."

    def add_arguments(self, parser):
        parser.add_argument("card", help="path to the case card JSON")
        parser.add_argument("--game-images", action="store_true", help="also import existing pictures from healthcaregame")
        parser.add_argument("--game-dir", default=str(settings.HEALTHCAREGAME_DIR))

    def handle(self, *args, card, game_images, game_dir, **opts):
        path = Path(card)
        if not path.exists():
            raise CommandError(f"not found: {path}")
        seed_defaults()
        case, stats = import_case_card(load_card(path))
        self.stdout.write(self.style.SUCCESS(f"case {case.code}: {stats}"))
        if game_images:
            self.stdout.write(self.style.SUCCESS(f"library: {import_game_images(Path(game_dir), case.code)}"))
