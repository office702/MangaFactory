"""Import real reference photos of equipment / rooms into the library and attach them to assets.

A photo is matched to assets by the start of its file name (e.g. 可视喉镜3.jpg -> video_laryngoscope), using
REFERENCE_MAP below; unmatched photos are still imported, just not attached. Photos whose names match a
--needs-review pattern (default: ICU) are imported as "待审核" — never attached to an asset and never sent to
an external image model — because they show real patients.

    python manage.py import_reference_photos "D:/…/12.10 医疗素材库补充" --batch "12.10 医疗素材库补充"
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from studio.models import Asset, LibraryImage
from studio.services.importer import IMAGE_EXT, _add_library_file

# file-name prefix -> (asset codes to attach to, note)
REFERENCE_MAP = {
    "人工鼻": (["hme_filter"], "人工鼻（湿热交换过滤器）实物：绿色半透明"),
    "储气囊": (["reservoir_bag", "anesthesia_machine"], "绿色储气囊实物"),
    "充气式医用升温仪": (["forced_air_warmer"], "充气式升温仪实物"),
    "加温仪": (["fluid_warmer", "blood_warmer"], "落地式输液 / 输血加温仪实物（机身品牌文字生成时去掉）"),
    "加温管": ([], "加温仪一次性加温管路（包装袋内），仅存档"),
    "可伸缩波纹连接管": (["catheter_mount"], "可伸缩波纹延长管 + 三通实物"),
    "可视喉镜": (["video_laryngoscope"], "可视喉镜实物：金属手柄，末端灰色显示屏"),
    "吸引瓶": (["suction_stand_steel"], "本院不锈钢双吸引罐实物"),
    "呼吸回路包": (["breathing_circuit", "face_mask"], "呼吸回路包：波纹管 + 绿色过滤器 + 蓝色接头 + 面罩"),
    "喉罩": (["lma"], "喉罩气道导管实物（包装内）"),
    "手术室壁橱": (["or_standard"], "本院手术室嵌墙壁橱：浅灰蓝喷漆钢柜"),
    "超声机": (["ultrasound_machine"], "便携超声机实物"),
    "麻醉呼吸管路": (["breathing_circuit"], "麻醉呼吸管路实物"),
    "麻醉牙垫": (["bite_block"], "麻醉牙垫实物"),
    "麻醉面罩": (["face_mask"], "麻醉面罩实物：透明罩体、蓝色垫圈"),
}
MAX_REFS_PER_ASSET = 3  # enough to show the object; leaves room for the base picture when generating


class Command(BaseCommand):
    help = "Import real equipment / room photos into the library and attach them to the matching assets."

    def add_arguments(self, parser):
        parser.add_argument("folder")
        parser.add_argument("--batch", default="", help="批次名，写进标签和标题，如 12.10 医疗素材库补充")
        parser.add_argument("--needs-review", nargs="*", default=["ICU"],
                            help="文件名包含这些词的照片按「待审核」导入（真实患者），不挂到资产上")

    def handle(self, folder, batch="", needs_review=None, **opts):
        root = Path(folder)
        if not root.is_dir():
            raise CommandError(f"目录不存在：{root}")
        batch = batch or root.name
        review_words = needs_review or []
        added = attached = 0
        for path in sorted(p for p in root.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXT):
            stem = path.stem
            sensitive = any(w and w in stem for w in review_words)
            key = next((k for k in sorted(REFERENCE_MAP, key=len, reverse=True) if stem.startswith(k)), None)
            codes, note = REFERENCE_MAP.get(key, ([], ""))
            if sensitive:
                codes, note = [], "真实患者照片（面部可见、未打码）：待审核，不得发送给外部生图模型；仅作环境参考"
            lib, new = _add_library_file(path, defaults=dict(
                title=f"{batch}/{path.name}", kind=LibraryImage.Kind.REFERENCE_PHOTO,
                source=LibraryImage.Source.REAL_PHOTO, usage=LibraryImage.Usage.REFERENCE_ONLY,
                privacy_status=LibraryImage.Privacy.NEEDS_REVIEW if sensitive else LibraryImage.Privacy.CLEAN,
                tags=[t for t in [batch, "实物参考", key or "", "真实患者" if sensitive else ""] if t], notes=note,
            ))
            added += new
            mark = "待审核" if sensitive else "可用"
            linked = []
            for code in codes:
                for asset in Asset.objects.filter(code=code, variant_label=""):
                    if asset.references.filter(pk=lib.pk).exists():
                        continue
                    if asset.references.count() >= MAX_REFS_PER_ASSET:
                        continue
                    asset.references.add(lib)
                    linked.append(asset.name)
                    attached += 1
            self.stdout.write(f"  {'+' if new else '='} {path.name} [{mark}]" + (f" -> {'、'.join(linked)}" if linked else ""))
        self.stdout.write(self.style.SUCCESS(f"新入库 {added} 张，挂到资产 {attached} 次"))
