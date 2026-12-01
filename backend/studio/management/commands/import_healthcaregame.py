from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from studio.models import TopicType
from studio.services.importer import import_case, import_game_images
from studio.services.planner import plan_shot
from studio.services.seed import seed_defaults


class Command(BaseCommand):
    help = (
        "Import a healthcaregame case (node/question structure) and its existing AI-generated pictures "
        "into the library. Real-photo folders are skipped."
    )

    def add_arguments(self, parser):
        parser.add_argument("case_code", help="game case id, e.g. lmx-liver")
        parser.add_argument("--game-dir", default=str(settings.HEALTHCAREGAME_DIR))
        parser.add_argument("--topic", default="open-hepatobiliary", help="topic type (surgery type) code")
        parser.add_argument("--no-images", action="store_true", help="only import the case structure")
        parser.add_argument("--no-plan", action="store_true", help="do not run the rule planner on new shots")

    def handle(self, *args, case_code, game_dir, topic, no_images, no_plan, **opts):
        game = Path(game_dir)
        if not (game / "anesthesia-game" / "cases" / case_code / "case.js").exists():
            raise CommandError(f"case.js not found for {case_code} under {game}")
        seed_defaults()
        topic_type = TopicType.objects.filter(code=topic).first()
        if topic_type is None:
            raise CommandError(f"unknown topic type: {topic}")
        case, stats = import_case(game, case_code, topic_type)
        self.stdout.write(self.style.SUCCESS(f"case {case.code}: {stats}"))
        if not no_plan:
            for shot in case.shots.filter(spec={}):
                plan_shot(shot)
            self.stdout.write(f"planned {case.shots.count()} shots")
        if not no_images:
            self.stdout.write(self.style.SUCCESS(f"library: {import_game_images(game, case_code)}"))
