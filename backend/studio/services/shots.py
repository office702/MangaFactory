"""Hand-made shots: add a node, a question or an extra scene to a case (game folder path generated for you)."""
from __future__ import annotations

import copy
import re

from rest_framework.exceptions import ValidationError

from ..models import Case, NodeShot

PHASES = ("术前", "术中", "术后")
PHASE_DIR = {"术前": "1-术前", "术中": "2-术中", "术后": "3-术后"}
_BAD = re.compile(r'[\\/:*?"<>|\s]+')


def clean_folder(name: str, limit: int = 24) -> str:
    """A folder name that works on Windows and in the game: no path characters, no spaces, not too long."""
    name = _BAD.sub("", (name or "").strip()).strip(".")
    name = re.sub(r"[？?。，,；;：！!、（）()]+.*$", "", name) or name  # keep the first clause of a question
    return name[:limit]


def _node_main(case: Case, order: int) -> NodeShot | None:
    shots = list(case.shots.filter(node_order=order))
    if not shots:
        return None
    nodes = [s for s in shots if not s.question_number] or shots
    return min(nodes, key=lambda s: len(s.target_dir))


def _new_node_order(case: Case, phase: str) -> int:
    same = list(case.shots.filter(phase=phase).values_list("node_order", flat=True))
    if same:
        return max(same) + 5
    later = [p for p in PHASES[PHASES.index(phase) + 1:]] if phase in PHASES else []
    after = list(case.shots.filter(phase__in=later).values_list("node_order", flat=True))
    if after:
        return min(after) - 5
    return max(list(case.shots.values_list("node_order", flat=True)) or [0]) + 10


def _phase_node_dirs(case: Case, phase: str) -> set[str]:
    prefix = PHASE_DIR.get(phase, phase) + "/"
    return {"/".join(s.target_dir.split("/")[:2]) for s in case.shots.filter(target_dir__startswith=prefix)}


def create_shot(case: Case, *, kind: str = "question", phase: str = "", node_order: int | None = None,
                node_name: str = "", scene_key: str = "", question_number: int | None = None,
                question_text: str = "", description: str = "", folder: str = "",
                copy_from: NodeShot | None = None, spec: dict | None = None) -> NodeShot:
    """kind: "node" = a new node (its node picture), "question" = a question picture inside a node,
    "scene" = an extra picture inside a node without a question (like the game's 气道评估-张口 folders)."""
    from .planner import plan_shot

    if kind not in ("node", "question", "scene"):
        raise ValidationError({"kind": "kind 只能是 node / question / scene"})

    if kind == "node" or node_order in (None, ""):
        if kind != "node":
            raise ValidationError({"node_order": "请选择要放进哪个节点，或者新建节点"})
        if phase not in PHASES:
            raise ValidationError({"phase": "阶段只能是 术前 / 术中 / 术后"})
        name = clean_folder(node_name, 20)
        if not name:
            raise ValidationError({"node_name": "请填写节点名称"})
        index = len(_phase_node_dirs(case, phase)) + 1
        node_dir = f"{PHASE_DIR[phase]}/{index}-{name}"
        target_dir = node_dir
        fields = dict(phase=phase, node_key=f"custom-{index}", node_name=node_name.strip(),
                      node_order=_new_node_order(case, phase), scene_key=scene_key or "", question_number=None)
    else:
        main = _node_main(case, int(node_order))
        if main is None:
            raise ValidationError({"node_order": "节点不存在"})
        node_dir = "/".join(main.target_dir.split("/")[:2])
        fields = dict(phase=main.phase, node_key=main.node_key, node_name=main.node_name, node_order=main.node_order,
                      scene_key=scene_key or main.scene_key)
        if kind == "question":
            try:
                number = int(question_number)
            except (TypeError, ValueError):
                raise ValidationError({"question_number": "请填写题号（数字）"})
            sub = clean_folder(folder) or clean_folder(question_text) or "考题"
            target_dir = f"{node_dir}/q{number:02d}-{sub}"
            fields["question_number"] = number
        else:
            sub = clean_folder(folder) or clean_folder(description) or "补充场景"
            target_dir = f"{node_dir}/{sub}"
            fields["question_number"] = None

    if case.shots.filter(target_dir=target_dir).exists():
        raise ValidationError({"folder": f"目录「{target_dir}」已经有画面了，换一个名字"})

    shot = NodeShot.objects.create(
        case=case, target_dir=target_dir, question_text=question_text.strip(), description=description.strip(),
        mirror=fields.get("scene_key") == "ward", mode=(copy_from.mode if copy_from else NodeShot.Mode.COLLAGE),
        **fields,
    )
    if copy_from is not None:
        shot.spec = copy.deepcopy(copy_from.spec)
        shot.layout = copy.deepcopy(copy_from.layout)
        shot.save(update_fields=["spec", "layout"])
        return plan_shot(shot)
    if spec:
        shot.spec = spec
        shot.save(update_fields=["spec"])
        return plan_shot(shot)
    return plan_shot(shot, reset=True)
