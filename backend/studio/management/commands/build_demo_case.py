from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from studio.services.demo import build_demo


class Command(BaseCommand):
    help = "Build a full mock test example for a case card: temp cast/instrument anchors, collage drafts, candidates."

    def add_arguments(self, parser):
        parser.add_argument("case_code", nargs="?", default="lmx-liver")
        parser.add_argument("--card", help="case card path (default: cases/<case_code>/case-card.json)")
        parser.add_argument("--game-dir", default=str(settings.HEALTHCAREGAME_DIR))
        parser.add_argument("--no-cg", action="store_true", help="only build assets and drafts")

    def handle(self, *args, case_code, card, game_dir, no_cg, **opts):
        path = Path(card) if card else settings.REPO_DIR / "cases" / case_code / "case-card.json"
        if not path.exists():
            raise CommandError(f"case card not found: {path}")
        result = build_demo(path, Path(game_dir), with_cg=not no_cg, log=self.stdout.write)
        self.stdout.write(self.style.SUCCESS(f"done: {result}"))
