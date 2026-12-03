"""Import from healthcaregame: case structure (case.js + case.json) and existing pictures into the library."""
from __future__ import annotations

import json
import re
from pathlib import Path

from django.db import transaction

from ..models import Asset, Case, LayoutProfile, LibraryImage, NodeShot, TopicType
from .images import make_thumbnail, open_image, safe_stem, save_image_field, sha256_bytes, suffix_of

IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp"}
# Folders holding real photographs (patient faces, records). Never imported automatically.
REAL_PHOTO_MARKERS = ("实拍", "照片", "病例参考")
PHASE_ORDER = {"术前": 0, "术中": 1, "术后": 2}


def load_case_js(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    start = text.index("{", text.index("CASE_DATA"))
    end = text.rindex("}")
    return json.loads(text[start : end + 1])


def _strip_prefix(dir_path: str, case_code: str) -> str:
    prefix = f"assets/scenes/{case_code}/"
    return dir_path[len(prefix):] if dir_path.startswith(prefix) else dir_path


def _node_for_dir(nodes: list[dict], node_dir: str) -> dict | None:
    last = node_dir.rstrip("/").split("/")[-1]
    label = last.split("-", 1)[-1]
    for n in nodes:
        if n["name"] == label or n["name"].startswith(label) or label.startswith(n["name"][:len(label)]):
            return n
    return None


def _join(*parts) -> str:
    """Join non-empty text blocks, dropping repeats (stage intro and question scene are often identical)."""
    out = []
    for p in parts:
        p = (p or "").strip()
        if p and p not in out and not any(p in o for o in out):
            out.append(p)
    return "\n".join(out)


def _patient_summary(notice: list) -> str:
    items = {k: v for k, v in notice if isinstance(k, str)}
    parts = []
    sex_age = next((v for k, v in items.items() if "性别" in k), "")
    if sex_age:
        sex, _, age = sex_age.partition("/")
        parts.append(f"{sex.strip()}性，{age.strip()}" if sex.strip() in ("男", "女") else sex_age)
    hw = next((v for k, v in items.items() if "身高" in k), "")
    if hw:
        parts.append("身高 / 体重 " + hw)
    bmi = next((v for k, v in items.items() if "体质" in k or "BMI" in k), "")
    if bmi:
        parts.append(f"BMI {bmi}")
    return "，".join(parts)


@transaction.atomic
def import_case(game_dir: Path, case_code: str, topic_type: TopicType | None = None) -> tuple[Case, dict]:
    game_dir = Path(game_dir)
    data = load_case_js(game_dir / "anesthesia-game" / "cases" / case_code / "case.js")
    case_json_path = game_dir / "cases" / case_code / "case.json"
    nodes = json.loads(case_json_path.read_text(encoding="utf-8"))["nodes"] if case_json_path.exists() else []

    layout = LayoutProfile.objects.filter(is_default=True).first()
    case, created = Case.objects.update_or_create(
        code=case_code,
        defaults={
            "title": data.get("surgery") or case_code,
            "surgery": data.get("surgery", ""),
            "notice": data.get("notice", []),
            "patient_summary": _patient_summary(data.get("notice", [])),
            "raw": {"case_js": {k: data[k] for k in ("id", "surgery", "notice", "flow") if k in data}, "nodes": nodes},
            **({"topic_type": topic_type} if topic_type else {}),
        },
    )
    if case.layout is None and layout:
        case.layout = layout
        case.save(update_fields=["layout"])
    if not case.casting:
        from ..seed_data import DEFAULT_CASTING

        case.casting = dict(DEFAULT_CASTING)
        case.kit = list(case.topic_type.kit) if case.topic_type else []
        case.save(update_fields=["casting", "kit"])

    shots: dict[str, dict] = {}
    order = {"n": 0}

    def node_shot(node_dir, phase, node_key, node_name, scene_key, description):
        rel = _strip_prefix(node_dir, case_code)
        if rel not in shots:
            order["n"] += 1
            shots[rel] = dict(phase=phase, node_key=node_key, node_name=node_name, node_order=order["n"] * 10,
                              scene_key=scene_key, question_number=None, question_text="", description=description,
                              mirror=scene_key == "ward")
        return shots[rel]

    def question_shot(q_dir, parent, number, text, description):
        rel = _strip_prefix(q_dir, case_code)
        shots[rel] = dict(phase=parent["phase"], node_key=parent["node_key"], node_name=parent["node_name"],
                          node_order=parent["node_order"], scene_key=parent["scene_key"], question_number=number,
                          question_text=text, description=description, mirror=parent["mirror"])

    for st in data.get("preop", {}).get("stages", []):
        q_dir, n_dir = st["imageDirs"][0], st["imageDirs"][-1]
        n = _node_for_dir(nodes, n_dir) or {}
        parent = node_shot(n_dir, "术前", n.get("id", ""), n.get("name", st.get("location", "")), st.get("scene", n.get("scene_key", "")), n.get("scene", ""))
        question_shot(q_dir, parent, st.get("number"), st.get("text", ""), parent["description"])

    for st in data.get("stages", []):
        n_dir = st["imageDirs"][0]
        node_id = st["id"].rsplit("-", 1)[-1]
        n = next((x for x in nodes if x["id"] == node_id), {})
        desc = _join(st.get("intro", ""), st.get("history", ""))
        parent = node_shot(n_dir, "术中", node_id, st["name"], st["id"].rsplit("-", 1)[0], desc)
        for q in st.get("questions", []):
            qdesc = _join(st.get("intro", ""), q.get("scene", ""), q.get("context", ""))
            question_shot(q["imageDirs"][0], parent, q.get("number"), q.get("text", ""), qdesc)

    review = data.get("review")
    if review:
        q_dir, n_dir = review["imageDirs"][0], review["imageDirs"][-1]
        n = _node_for_dir(nodes, n_dir) or next((x for x in nodes if x.get("phase") == "术后"), {})
        parent = node_shot(n_dir, "术后", n.get("id", ""), n.get("name", "术后"), n.get("scene_key", "icu"), n.get("scene", ""))
        question_shot(q_dir, parent, review.get("number"), review.get("text", ""), _join(parent["description"], review.get("context", "")))

    created_n = updated_n = 0
    for rel, fields in shots.items():
        _, was_created = NodeShot.objects.update_or_create(case=case, target_dir=rel, defaults=fields)
        created_n += was_created
        updated_n += not was_created
    bootstrapped = bootstrap_case_assets(case)
    return case, {"shots_created": created_n, "shots_updated": updated_n, "case_assets_created": bootstrapped}


def bootstrap_case_assets(case: Case) -> int:
    """Create case-scoped assets (the patient and its clinical states) from the topic template."""
    if not case.topic_type:
        return 0
    specs = (case.topic_type.step_template or {}).get("_case_assets", [])
    made = 0
    for spec in specs:
        appearance = spec.get("locked_appearance", "").replace("{patient}", case.patient_summary or "")
        base, created = Asset.objects.get_or_create(
            code=spec["code"], variant_label="", scope=Asset.Scope.CASE, case=case,
            defaults=dict(name=spec["name"], asset_type=spec["asset_type"], category=spec.get("category", ""),
                          locked_appearance=appearance, correctness_notes=spec.get("correctness_notes", ""),
                          tags=spec.get("tags", []), transparent=spec.get("transparent", spec["asset_type"] in ("character", "item"))),
        )
        made += created
        for v in spec.get("variants", []):
            _, vcreated = Asset.objects.get_or_create(
                code=spec["code"], variant_label=v["label"], scope=Asset.Scope.CASE, case=case,
                defaults=dict(name=v["name"], asset_type=base.asset_type, category=base.category, parent=base,
                              variant_instruction=v.get("instruction", ""), correctness_notes=v.get("correctness_notes", ""),
                              tags=v.get("tags", []), transparent=base.transparent),
            )
            made += vcreated
    return made


def _classify(rel_parts: list[str]) -> dict:
    """Derive phase / node / question from a path under assets/scenes/<case>/."""
    info = {"phase": "", "node_name": "", "question_number": None}
    if rel_parts and re.match(r"^\d-(术前|术中|术后)$", rel_parts[0]):
        info["phase"] = rel_parts[0].split("-", 1)[1]
    if len(rel_parts) > 1:
        info["node_name"] = rel_parts[1].split("-", 1)[-1]
    if len(rel_parts) > 2:
        m = re.match(r"^q(\d+)", rel_parts[2])
        if m:
            info["question_number"] = int(m.group(1))
    return info


def _add_library_file(path: Path, *, defaults: dict) -> tuple[LibraryImage | None, bool]:
    data = path.read_bytes()
    digest = sha256_bytes(data)
    existing = LibraryImage.objects.filter(sha256=digest).first()
    if existing:
        return existing, False
    img = open_image(data)
    lib = LibraryImage(sha256=digest, width=img.width, height=img.height, source_path=str(path), **defaults)
    stem = safe_stem(path.stem)
    save_image_field(lib.image, data, f"{stem}{suffix_of(path)}")
    save_image_field(lib.thumbnail, make_thumbnail(data), f"{stem}.webp")
    lib.save()
    return lib, True


def import_game_images(game_dir: Path, case_code: str) -> dict:
    """Existing AI-generated game pictures for a case, plus shared overlays, into the library."""
    game_dir = Path(game_dir)
    assets_dir = game_dir / "anesthesia-game" / "assets"
    scenes = assets_dir / "scenes" / case_code
    case = Case.objects.filter(code=case_code).first()
    stats = {"added": 0, "duplicates": 0, "skipped_real_photos": 0, "skipped_other": 0}
    if scenes.is_dir():
        for path in sorted(scenes.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(scenes)
            if any(m in part for part in rel.parts[:-1] for m in REAL_PHOTO_MARKERS):
                stats["skipped_real_photos"] += 1
                continue
            if path.name.startswith(".") or path.suffix.lower() not in IMAGE_EXT:
                stats["skipped_other"] += 1
                continue
            info = _classify(list(rel.parts[:-1]))
            target_dir = "/".join(rel.parts[:-1])
            placeholder = "占位" in path.name
            tags = [t for t in [case_code, info["phase"], info["node_name"], "placeholder" if placeholder else ""] if t]
            dup = LibraryImage.objects.filter(sha256=sha256_bytes(path.read_bytes())).first()
            if dup is not None:
                # same picture used again in another game folder: remember that folder too
                if target_dir and target_dir != dup.target_dir and target_dir not in (dup.also_dirs or []):
                    dup.also_dirs = [*(dup.also_dirs or []), target_dir]
                    dup.save(update_fields=["also_dirs"])
                stats["duplicates"] += 1
                continue
            lib, added = _add_library_file(path, defaults=dict(
                title=f"{target_dir}/{path.name}" if target_dir else path.name,
                kind=LibraryImage.Kind.EXAMPLE_CG, source=LibraryImage.Source.AI_GENERATED,
                usage=LibraryImage.Usage.SHIPPABLE, privacy_status=LibraryImage.Privacy.CLEAN,
                tags=tags, case=case, target_dir=target_dir, **info,
                notes="healthcaregame 现有游戏画面（导入时间以记录为准）" + ("；文件名标注为临时占位" if placeholder else ""),
            ))
            stats["added" if added else "duplicates"] += 1
    for path in sorted((assets_dir / "hands").glob("*.webp")) if (assets_dir / "hands").is_dir() else []:
        gesture, _, side = path.stem.partition("-")
        _, added = _add_library_file(path, defaults=dict(
            title=f"hands/{path.name}", kind=LibraryImage.Kind.OVERLAY, source=LibraryImage.Source.AI_GENERATED,
            usage=LibraryImage.Usage.SHIPPABLE, privacy_status=LibraryImage.Privacy.CLEAN,
            tags=["hands", gesture, side], notes="第一视角手部透明叠加层（游戏 assets/hands）",
        ))
        stats["added" if added else "duplicates"] += 1
    return stats
