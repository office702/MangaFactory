"""Step ⑦: write locked CGs into the game's scene folder layout.

Files are named mf-<shot>-<candidate>.webp so re-exporting only replaces our own files and
never touches hand-placed pictures or the folder's 提示词.md. A sidecar manga-factory.md in
each folder records the prompt, references and checklist used.
"""
from __future__ import annotations

import json
from pathlib import Path

from django.conf import settings
from django.utils import timezone

from ..models import Case
from .images import read_field
from .postprocess import fit_to_layout

PREFIX = "mf-"


def export_case(case: Case, root: Path | None = None, write_notes: bool = True) -> dict:
    root = Path(root or settings.EXPORT_SCENES_DIR)
    layout = case.layout
    width, height = (layout.width, layout.height) if layout else (1672, 941)
    fmt = layout.output_format if layout else "webp"
    case_dir = root / case.code
    written, removed, manifest = [], [], []
    for shot in case.shots.prefetch_related("candidates__batch"):
        locked = list(shot.candidates.filter(locked=True).select_related("batch"))
        target = case_dir / Path(*shot.target_dir.split("/"))
        keep = set()
        if locked:
            target.mkdir(parents=True, exist_ok=True)
        for cand in locked:
            name = f"{PREFIX}{shot.id}-{cand.id}.{fmt}"
            keep.add(name)
            (target / name).write_bytes(fit_to_layout(read_field(cand.image), width, height, fmt))
            written.append(f"{shot.target_dir}/{name}")
            manifest.append({
                "shot_id": shot.id, "candidate_id": cand.id, "phase": shot.phase, "node": shot.node_name,
                "question": shot.question_number, "game_path": f"{shot.game_dir}/{name}",
                "references": [{k: r[k] for k in ("index", "role", "label", "kind", "id", "version")} for r in cand.batch.references],
            })
        if target.is_dir():
            for old in target.glob(f"{PREFIX}*"):
                if old.name not in keep and old.suffix != ".md":
                    old.unlink()
                    removed.append(f"{shot.target_dir}/{old.name}")
        if locked and write_notes:
            cand = locked[0]
            lines = [
                f"# manga-factory 生成记录 · {shot}", "",
                f"导出时间：{timezone.localtime():%Y-%m-%d %H:%M}", f"定稿张数：{len(locked)}", "",
                "## 提示词", "", cand.batch.prompt, "",
                "## 参考图", "",
                *[f"- 参考图 {r['index']}：{r['label']}（{r['kind']} #{r['id']} v{r['version']}）" for r in cand.batch.references],
                "", "## 临床核对清单", "", *[f"- {c}" for c in shot.checklist], "",
            ]
            (target / "manga-factory.md").write_text("\n".join(lines), encoding="utf-8")
    if manifest:
        case_dir.mkdir(parents=True, exist_ok=True)
        (case_dir / "manga-factory-manifest.json").write_text(
            json.dumps({"case": case.code, "exported_at": timezone.now().isoformat(), "images": manifest}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
    return {"root": str(root), "case_dir": str(case_dir), "written": written, "removed": removed}
