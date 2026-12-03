"""Import finished scene pictures (made outside the workbench) into a case's shots, by game folder layout.

The folder mirrors the game's assets/scenes/<case>/ tree, e.g.

    <folder>/1-术前/1-病例浏览与床旁访视/ward.png                      -> node picture
    <folder>/1-术前/1-病例浏览与床旁访视/q01-麻醉前访视/visit-1.png     -> question q01

(`<folder>/<case code>/1-术前/...` also works.) Every picture becomes a candidate of the matching shot;
with --lock they are finalized right away and go out with the next export.

    python manage.py import_shot_images ../inbox/shots --case lmx-liver [--lock] [--dry-run] [--move]
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from studio.models import Case
from studio.services.uploads import IMAGE_EXT, add_shot_uploads


class Command(BaseCommand):
    help = "Import finished pictures laid out like the game's scene folders as candidates of the matching shots."

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--case", required=True, help="病例 code，例如 lmx-liver")
        parser.add_argument("--lock", action="store_true", help="导入后直接定稿（否则作为候选图，在画布上审核后再定稿）")
        parser.add_argument("--dry-run", action="store_true", help="只检查目录能否对上画面，不导入")
        parser.add_argument("--move", action="store_true", help="导入成功后把文件移到 folder/_imported/")

    def handle(self, folder, case, lock=False, dry_run=False, move=False, **opts):
        root = Path(folder)
        if not root.is_dir():
            raise CommandError(f"目录不存在：{root}")
        kase = Case.objects.filter(code=case).first()
        if kase is None:
            raise CommandError(f"病例不存在：{case}")
        if (root / case).is_dir():
            root = root / case
        shots = {s.target_dir.strip("/"): s for s in kase.shots.all()}

        groups: dict[str, list[Path]] = {}
        unmatched: list[str] = []
        for path in sorted(root.rglob("*")):
            if not path.is_file() or path.suffix.lower() not in IMAGE_EXT or path.name.startswith("."):
                continue
            rel = path.relative_to(root)
            if rel.parts and rel.parts[0] == "_imported":
                continue
            target = "/".join(rel.parts[:-1])
            if target in shots:
                groups.setdefault(target, []).append(path)
            else:
                unmatched.append(str(rel))

        total = 0
        for target, paths in groups.items():
            shot = shots[target]
            label = f"{shot.node_name}" + (f" · q{shot.question_number:02d}" if shot.question_number else " · 节点画面")
            if dry_run:
                self.stdout.write(f"  = {target}  ({len(paths)} 张) -> {label}")
                total += len(paths)
                continue
            batch = add_shot_uploads(shot, [(p.name, p.read_bytes()) for p in paths], lock=lock,
                                     note=f"外部上传（{root}）：" + "、".join(p.name for p in paths))
            total += len(paths)
            self.stdout.write(self.style.SUCCESS(f"  ✓ {target}  {len(paths)} 张 -> {label}（批次 #{batch.id}{'，已定稿' if lock else ''}）"))
            if move:
                for p in paths:
                    dest = root / "_imported" / p.relative_to(root)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    p.replace(dest)
        for rel in unmatched:
            self.stdout.write(self.style.WARNING(f"  ? {rel}: 目录对不上 {case} 的任何画面"))
        verb = "可导入" if dry_run else ("已导入并定稿" if lock else "已导入为候选图")
        self.stdout.write(f"{verb} {total} 张（{len(groups)} 个画面），对不上的 {len(unmatched)} 张")
