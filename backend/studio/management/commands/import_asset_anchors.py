"""Import finished asset pictures (e.g. produced by another agent / artist) from an inbox folder as locked anchors.

File naming (one picture per asset):
    <code>.png              主资产，例如 anesthesia_machine.png
    <code>@<variant>.png    差分，例如 actor_zhang_wei@operating.png、patient@or_draped.png
Optional sidecar `<same name>.txt` / `.md`: provenance (source picture, prompt) -> stored as library notes.
Case-scoped assets (patient, family_*) are looked up in --case first.

    python manage.py import_asset_anchors ../inbox/assets --case lmx-liver [--dry-run] [--move]
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.db.models import Case as DbCase, IntegerField, Value, When

from studio.models import Asset, Case, LibraryImage
from studio.services import locking
from studio.services.images import make_thumbnail, open_image, safe_stem, save_image_field, sha256_bytes, suffix_of

IMAGE_EXT = {".png", ".webp", ".jpg", ".jpeg"}


def find_asset(code: str, variant: str, case: Case | None) -> Asset | None:
    qs = Asset.objects.filter(code=code, variant_label=variant)
    if case is not None:
        qs = qs.filter(case__isnull=True) | qs.filter(case=case)
    # most specific scope wins: case -> topic_type -> global
    qs = qs.annotate(rank=DbCase(When(scope="case", then=Value(0)), When(scope="topic_type", then=Value(1)),
                                 default=Value(2), output_field=IntegerField()))
    return qs.order_by("rank").first()


class Command(BaseCommand):
    help = "Import finished asset pictures from an inbox folder (<code>[@variant].png) as locked anchors."

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--case", help="病例 code，用于病例级资产（患者、家属）")
        parser.add_argument("--dry-run", action="store_true", help="只检查命名和对应资产，不导入")
        parser.add_argument("--move", action="store_true", help="导入成功后把文件移到 folder/_imported/")

    def handle(self, folder, case=None, dry_run=False, move=False, **opts):
        root = Path(folder)
        if not root.is_dir():
            raise CommandError(f"目录不存在：{root}")
        kase = None
        if case:
            kase = Case.objects.filter(code=case).first()
            if kase is None:
                raise CommandError(f"病例不存在：{case}")
        files = sorted(p for p in root.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT)
        ok = missing = 0
        for path in files:
            code, _, variant = path.stem.partition("@")
            asset = find_asset(code.strip(), variant.strip(), kase)
            if asset is None:
                missing += 1
                self.stdout.write(self.style.WARNING(f"  ? {path.name}: 找不到资产 {code}{'@' + variant if variant else ''}"))
                continue
            if asset.parent_id and not dry_run and asset.parent.status != Asset.Status.LOCKED:
                self.stdout.write(self.style.WARNING(f"  ! {path.name}: 主资产「{asset.parent.name}」尚未定稿，差分照样导入"))
            if dry_run:
                self.stdout.write(f"  = {path.name} -> {asset.name}（{asset.get_scope_display()}）")
                ok += 1
                continue
            data = path.read_bytes()
            notes = ""
            for ext in (".txt", ".md"):
                side = path.with_suffix(ext)
                if side.exists():
                    notes = side.read_text(encoding="utf-8")[:4000]
            digest = sha256_bytes(data)
            lib = LibraryImage.objects.filter(sha256=digest).first()
            if lib is None:
                img = open_image(data)
                lib = LibraryImage(
                    sha256=digest, width=img.width, height=img.height, title=f"资产定稿/{path.name}",
                    kind=LibraryImage.Kind.OTHER, source=LibraryImage.Source.AI_GENERATED,
                    usage=LibraryImage.Usage.SHIPPABLE, privacy_status=LibraryImage.Privacy.CLEAN,
                    tags=["资产定稿", "外部生图", code], notes=notes, source_path=str(path),
                )
                stem = safe_stem(path.stem.replace("@", "-"))
                save_image_field(lib.image, data, f"{stem}{suffix_of(path)}")
                save_image_field(lib.thumbnail, make_thumbnail(data), f"{stem}.webp")
                lib.save()
            asset = locking.lock_asset_from_library(asset, lib)
            # it is no longer a temporary stand-in
            if "临时锚点" in (asset.tags or []):
                asset.tags = [t for t in asset.tags if t != "临时锚点"]
                asset.save(update_fields=["tags"])
            ok += 1
            self.stdout.write(self.style.SUCCESS(f"  ✓ {path.name} -> {asset.name} v{asset.version}"))
            if move:
                dest = root / "_imported"
                dest.mkdir(exist_ok=True)
                for p in [path] + [path.with_suffix(e) for e in (".txt", ".md") if path.with_suffix(e).exists()]:
                    p.replace(dest / p.name)
        verb = "可导入" if dry_run else "已导入并定稿"
        self.stdout.write(f"{verb} {ok} 个，找不到资产 {missing} 个（共 {len(files)} 个文件）")
