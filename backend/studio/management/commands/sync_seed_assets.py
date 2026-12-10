"""Bring existing global items / scenes in line with seed_data.py (names, looks, clinical notes) and create new ones.

seed_defaults only creates what is missing; after editing an item's description in seed_data.py, run this so the
database (and therefore the prompts) follow. Assets whose look changed get the tag 需重新出图, because their locked
anchor picture still shows the old look.

    python manage.py sync_seed_assets --dry-run
    python manage.py sync_seed_assets
"""
from django.core.management.base import BaseCommand

from studio import seed_data
from studio.models import Asset
from studio.services.seed import seed_defaults

FIELDS = ("name", "category", "locked_appearance", "correctness_notes")
REDRAW_TAG = "需重新出图"


class Command(BaseCommand):
    help = "Update global items / scene bases from seed_data.py and create the ones that are missing."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, dry_run=False, **opts):
        before = set(Asset.objects.values_list("code", flat=True))
        if not dry_run:
            seed_defaults()
        created = sorted(set(Asset.objects.values_list("code", flat=True)) - before)
        for code in created:
            self.stdout.write(self.style.SUCCESS(f"  + 新建 {code}"))

        specs = list(seed_data.ITEMS) + [{k: v for k, v in s.items() if k != "variants"} for s in seed_data.SCENES]
        changed = 0
        for spec in specs:
            asset = Asset.objects.filter(code=spec["code"], variant_label="", scope=Asset.Scope.GLOBAL).first()
            if asset is None or spec["code"] in created:
                continue
            diff = {f: spec.get(f, "") for f in FIELDS if f in spec and (getattr(asset, f) or "") != (spec.get(f) or "")}
            if not diff:
                continue
            changed += 1
            looks = "locked_appearance" in diff
            self.stdout.write(f"  ~ {spec['code']}: 修改 {'、'.join(diff)}" + ("（外观变了，标记需重新出图）" if looks else ""))
            if dry_run:
                continue
            for f, v in diff.items():
                setattr(asset, f, v)
            if looks and asset.status == Asset.Status.LOCKED and REDRAW_TAG not in (asset.tags or []):
                asset.tags = [*(asset.tags or []), REDRAW_TAG]
            asset.save()
        verb = "将" if dry_run else "已"
        self.stdout.write(self.style.SUCCESS(f"{verb}新建 {len(created)} 个，{verb}修改 {changed} 个"))
        self.merge_topic(dry_run)

    def merge_topic(self, dry_run):
        """Additive only: new kit items, new keyword rules, new items in each scene step. Never removes or
        rewrites what someone edited in the web UI (风格与模板)."""
        from studio.models import TopicType

        topic = TopicType.objects.filter(code=seed_data.TOPIC_TYPE["code"]).first()
        if topic is None:
            return
        notes = []
        kit = list(topic.kit or [])
        for code in seed_data.TOPIC_KIT:
            if code not in kit:
                kit.append(code)
                notes.append(f"器械包 +{code}")
        tpl = dict(topic.step_template or {})
        kw = dict(tpl.get("_keywords") or {})
        for word, rule in seed_data.STEP_TEMPLATE.get("_keywords", {}).items():
            if word not in kw:
                kw[word] = rule
                notes.append(f"关键词 +{word}")
        tpl["_keywords"] = kw
        for key, step in seed_data.STEP_TEMPLATE.items():
            if key.startswith("_") or key not in tpl:
                continue
            have = [i if isinstance(i, str) else i.get("code") for i in tpl[key].get("items", [])]
            items = list(tpl[key].get("items", []))
            for item in step.get("items", []):
                code = item if isinstance(item, str) else item.get("code")
                if code not in have:
                    items.append(item)
                    notes.append(f"{key} 步骤 +{code}")
            tpl[key] = {**tpl[key], "items": items}
        for n in notes:
            self.stdout.write(f"  ~ 题目类型「{topic.name}」：{n}")
        if notes and not dry_run:
            topic.kit = kit
            topic.step_template = tpl
            topic.save(update_fields=["kit", "step_template"])
