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


# ---------------- 节点 / 画面的整理：删除、改名、换阶段、移动 ----------------

def delete_shot_files(shot: NodeShot):
    """Delete a shot together with its own picture files (media is kept in git, so leave no orphans)."""
    files = [shot.draft_image] + [f for c in shot.candidates.all() for f in (c.image, c.transparent_image, c.thumbnail)]
    names = [(f.storage, f.name) for f in files if f]
    shot.delete()
    for storage, name in names:
        try:
            storage.delete(name)
        except OSError:
            pass


def node_shots(case: Case, order: int) -> list[NodeShot]:
    shots = list(case.shots.filter(node_order=order))
    if not shots:
        raise ValidationError({"node_order": "节点不存在"})
    return shots


def node_dir_of(case: Case, order: int) -> str:
    main = _node_main(case, order)
    return "/".join(main.target_dir.split("/")[:2])


def delete_node(case: Case, order: int) -> int:
    shots = node_shots(case, order)
    for s in shots:
        delete_shot_files(s)
    return len(shots)


def _rename_prefix(shots: list[NodeShot], old: str, new: str):
    if old == new:
        return
    case = shots[0].case
    moved = {s.id: new + s.target_dir[len(old):] for s in shots if s.target_dir == old or s.target_dir.startswith(old + "/")}
    clash = case.shots.exclude(id__in=moved.keys()).filter(target_dir__in=list(moved.values())).first()
    if clash:
        raise ValidationError({"folder": f"目录「{clash.target_dir}」已经被别的画面占用了"})
    for s in shots:
        if s.id in moved:
            s.target_dir = moved[s.id]
            s.save(update_fields=["target_dir"])


def update_node(case: Case, order: int, *, node_name: str | None = None, phase: str | None = None,
                scene_key: str | None = None, rename_folder: bool = False) -> int:
    """Rename a node / change its phase or scene type. Returns the node's (possibly new) order.

    rename_folder also renames the game folder (e.g. 2-术中/6-拔管 -> 2-术中/6-气管拔管). Leave it off for nodes
    that came from the game, unless the game's folders are being renamed too. Changing the phase always moves the
    folder under the new phase (3-术后/…) and puts the node at the end of that phase.
    """
    shots = node_shots(case, order)
    old_dir = node_dir_of(case, order)
    fields: dict = {}
    name = (node_name or "").strip()
    if name:
        fields["node_name"] = name
    if scene_key is not None:
        fields["scene_key"] = scene_key
    new_dir = old_dir
    if phase and phase != shots[0].phase:
        if phase not in PHASES:
            raise ValidationError({"phase": "阶段只能是 术前 / 术中 / 术后"})
        index = len(_phase_node_dirs(case, phase)) + 1
        leaf = clean_folder(name, 20) if (rename_folder and name) else old_dir.split("/")[-1].split("-", 1)[-1]
        new_dir = f"{PHASE_DIR[phase]}/{index}-{leaf}"
        fields["phase"] = phase
        fields["node_order"] = _new_node_order(case, phase)
    elif rename_folder and name:
        prefix, _, _ = old_dir.split("/")[-1].partition("-")
        head = "/".join(old_dir.split("/")[:-1])
        leaf = clean_folder(name, 20)
        new_dir = f"{head}/{prefix}-{leaf}" if prefix.isdigit() else f"{head}/{leaf}"
    _rename_prefix(shots, old_dir, new_dir)
    if fields:
        case.shots.filter(id__in=[s.id for s in shots]).update(**fields)
    return fields.get("node_order", order)


def move_node(case: Case, order: int, direction: int) -> int:
    """Swap with the neighbouring node of the same phase (direction -1 = earlier, +1 = later). Returns the new order."""
    shots = node_shots(case, order)
    phase = shots[0].phase
    orders = sorted(set(case.shots.filter(phase=phase).values_list("node_order", flat=True)))
    i = orders.index(order)
    j = i + (1 if direction > 0 else -1)
    if j < 0 or j >= len(orders):
        raise ValidationError({"direction": "已经是本阶段第一个节点" if direction < 0 else "已经是本阶段最后一个节点"})
    other = orders[j]
    temp = max(case.shots.values_list("node_order", flat=True)) + 100000  # node_order cannot be negative
    case.shots.filter(node_order=order).update(node_order=temp)
    case.shots.filter(node_order=other).update(node_order=order)
    case.shots.filter(node_order=temp).update(node_order=other)
    return other


def relocate_shot(shot: NodeShot, *, node_order: int | None = None, folder: str | None = None) -> NodeShot:
    """Move a question / extra scene into another node, and/or rename its own folder (last part of the path)."""
    case = shot.case
    parts = shot.target_dir.split("/")
    is_main = len(parts) <= 2
    if is_main and node_order is not None and int(node_order) != shot.node_order:
        raise ValidationError({"node_order": "节点画面不能移到别的节点；要整体移动请用「节点设置」"})
    if is_main and folder:
        raise ValidationError({"folder": "节点画面的目录随节点名称一起改，请用「节点设置」"})
    leaf = clean_folder(folder) if folder else parts[-1]
    if folder and not leaf:
        raise ValidationError({"folder": "目录名不能为空"})
    if shot.question_number and folder and not re.match(r"^q\d+", leaf):
        leaf = f"q{shot.question_number:02d}-{leaf}"
    if node_order is not None and int(node_order) != shot.node_order:
        main = _node_main(case, int(node_order))
        if main is None:
            raise ValidationError({"node_order": "节点不存在"})
        base = "/".join(main.target_dir.split("/")[:2])
        shot.phase, shot.node_key, shot.node_name, shot.node_order = main.phase, main.node_key, main.node_name, main.node_order
    else:
        base = "/".join(parts[:-1])
    new_dir = f"{base}/{leaf}"
    if new_dir != shot.target_dir and case.shots.filter(target_dir=new_dir).exists():
        raise ValidationError({"folder": f"目录「{new_dir}」已经有画面了"})
    shot.target_dir = new_dir
    shot.save(update_fields=["target_dir", "phase", "node_key", "node_name", "node_order"])
    return shot
