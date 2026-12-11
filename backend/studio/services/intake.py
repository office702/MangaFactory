"""Surgery record + questions (from the future game backend) -> case card.

    intake ──► patient pool match (sex / age band / build)          code
           ──► staff names -> library actors (e.g. 高飞)            code
           ──► per question: scene template + one-line action        LLM (DeepSeek), or keyword fallback
           ──► validate against templates / library, assemble card  code
    card   ──► import_case_card (existing pipeline: match, collage, redraw, review, export)

The LLM never adds people or objects: templates fix who is on stage and the base item set, extra items must be
library codes, and the frame of every prompt (style, references, camera, layout, must-show / must-not) is built
by prompt_builder. See docs/病历接入格式.md.
"""
from __future__ import annotations

import re

from rest_framework.exceptions import ValidationError

from ..models import Asset, TopicType
from ..scene_templates import PATIENT_STATES, PHASE_DEFAULT, PHASE_DIR, SCENE_TEMPLATES, catalog_text
from . import llm

SCHEMA = "manga-factory/surgery-intake@0"
CARD_SCHEMA = "manga-factory/case-card@1"
PHASES = ("术前", "术中", "术后")

# Roles every case needs; a role the record names a doctor for is re-cast to that doctor's actor.
DEFAULT_CASTING = {
    "anesthesiologist": "actor_zhang_wei",
    "surgeon_main": "actor_wang_jian",
    "surgeon_assist": "actor_li_ming",
    "scrub_nurse": "actor_liu_fang",
    "circulating_nurse": "actor_chen_jing",
    "icu_doctor": "actor_sun_lei",
    "icu_nurse": "actor_wu_ting",
}
MAX_ACTION = 80
MAX_EXTRA_ITEMS = 3


# ---------- patient ----------
def age_band(age) -> str:
    try:
        a = float(age)
    except (TypeError, ValueError):
        return "mid"
    return "child" if a < 14 else "young" if a < 36 else "mid" if a < 60 else "old"


def build_band(p: dict) -> str:
    text = str(p.get("build", ""))
    if re.search(r"消瘦|偏瘦|瘦|恶病质|营养不良", text):
        return "thin"
    if re.search(r"肥胖|偏胖|胖|超重", text):
        return "heavy"
    if "中等" in text or "匀称" in text:
        return "avg"
    try:
        bmi = float(p["weight_kg"]) / (float(p["height_cm"]) / 100) ** 2
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return "avg"
    return "thin" if bmi < 18.5 else "heavy" if bmi >= 28 else "avg"


def pool_code(p: dict) -> str:
    sex = "f" if str(p.get("sex", "")).startswith(("女", "f", "F")) else "m"
    return f"pt_{sex}_{age_band(p.get('age'))}_{build_band(p)}"


# ---------- staff ----------
def actor_for_name(name: str) -> Asset | None:
    """Library actor whose name starts with the doctor's name, e.g. 高飞 -> 「高飞（主麻医生）」."""
    name = (name or "").strip()
    if not name:
        return None
    return (Asset.objects.filter(asset_type=Asset.Type.CHARACTER, parent=None, scope=Asset.Scope.GLOBAL,
                                 name__startswith=name).exclude(category="patient").first())


def cast_staff(staff: dict) -> tuple[dict, list[str]]:
    casting, notes = dict(DEFAULT_CASTING), []
    for role, name in (staff or {}).items():
        if not name:
            continue
        actor = actor_for_name(name)
        if actor:
            casting[role] = actor.code
        else:
            notes.append(f"素材库没有「{name}」的人物，{role} 暂用 {casting.get(role) or '（未选角）'}，需补拍/补素材")
    return casting, notes


# ---------- planning ----------
def item_catalog(surgery_type: str | None) -> dict[str, str]:
    qs = Asset.objects.filter(asset_type=Asset.Type.ITEM, parent=None)
    out = {}
    for a in qs:
        if a.scope == Asset.Scope.CASE:
            continue
        if a.scope == Asset.Scope.TOPIC and (not surgery_type or not a.topic_type or a.topic_type.code != surgery_type):
            continue
        out[a.code] = a.name
    return out


def keyword_template(text: str, phase: str) -> str:
    best, score = PHASE_DEFAULT.get(phase, "surgery_ongoing"), 0
    for key, t in SCENE_TEMPLATES.items():
        s = sum(len(a) for a in t.get("aliases", []) if a.lower() in text.lower())
        s += 1 if s and t["phase"] == phase else 0
        if s > score:
            best, score = key, s
    return best


def fallback_plan(intake: dict) -> dict:
    nodes = []
    for n in intake["nodes"]:
        node_text = " ".join([n.get("name", ""), n.get("record", "")])
        qs = []
        for q in n.get("questions", []):
            qs.append({"number": q.get("number"), "template": keyword_template(q.get("text", "") + " " + node_text, n["phase"])})
        nodes.append({"key": n["key"], "template": keyword_template(node_text, n["phase"]), "questions": qs})
    return {"nodes": nodes}


SYSTEM = """你是麻醉教学游戏的分镜策划。游戏按手术节点出题，每道题配一张写实临床照片。
你的任务：根据手术病历和考题，为每个节点和每道题选择一个「通用场景模板」，并用一句话写出画面里人物正在做什么。

硬性规则（违反的内容会被程序丢弃）：
1. template 只能填模板列表里的 key。考点是文书、化验或数值解读时，选最贴近的场景（如 history_review），数值和文字由游戏另行叠加。
2. 不新增人物：人物只能是该模板列出的角色；模板列出的「可选触发」可以按病历开启（triggers 填触发 key）。
3. 不新增物品：extra_items 只能填器械清单里的 code，且必须与题目考点直接相关，最多 3 个；清单里没有但画面需要的东西写进 missing。
4. patient_state 只能从患者状态里选，留空表示用模板默认状态；状态必须与该节点的病历一致（如已插管就不能是清醒）。
5. action：中文一句话，不超过 60 字，写人物动作、互动与神态，可体现题目考点；不写镜头、风格、光线，不写屏幕上的文字或数字，不点名任何真实人物。
6. cast_actions：可选，{角色: 该角色在做什么（不超过 25 字）}，只能写模板里有的角色。
7. short_title：4–8 个字概括这道题，用作文件夹名。

只输出 JSON：
{"nodes":[{"key":"节点 key","template":"模板 key","action":"节点默认画面","questions":[
  {"number":题号,"short_title":"..","template":"..","action":"..","cast_actions":{},"patient_state":"","triggers":[],"extra_items":[],"missing":[],"reason":"为什么选这个场景（一句话）"}]}]}"""


def _llm_user_message(intake: dict, items: dict) -> str:
    p = intake.get("patient", {})
    lines = [
        "【手术概况】",
        f"术式：{intake.get('surgery', '')}；麻醉方式：{intake.get('anesthesia', '')}",
        f"患者：{p.get('sex', '')}性，{p.get('age', '')} 岁，体形 {p.get('build', '') or '未注明'}，手术部位 {p.get('surgical_site', '') or '未注明'}",
        "", "【节点与考题】",
    ]
    for n in intake["nodes"]:
        lines.append(f"节点 {n['key']}（{n['phase']}）：{n.get('name', '')}")
        if n.get("record"):
            lines.append(f"  病历/场景：{n['record']}")
        for q in n.get("questions", []):
            lines.append(f"  第 {q.get('number')} 题：{q.get('text', '')}")
    lines += ["", "【场景模板】", catalog_text(), "", "【患者状态】",
              "；".join(f"{k}={v['name']}" for k, v in PATIENT_STATES.items()),
              "", "【器械清单（code=名称）】", "；".join(f"{k}={v}" for k, v in sorted(items.items()))]
    return "\n".join(lines)


def llm_plan(intake: dict, items: dict) -> dict:
    return llm.chat_json(SYSTEM, _llm_user_message(intake, items))


# ---------- card assembly ----------
def _clean(text, limit: int) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip().strip("\"'“”")
    return text[:limit]


def _slug(text: str, fallback: str) -> str:
    text = re.sub(r"[\\/:*?\"<>|\s，。、；：？！（）()【】]+", "", text or "")
    return text[:10] or fallback


def shot_from_template(key: str, *, action: str = "", cast_actions: dict | None = None, patient_state: str = "",
                       triggers=(), extra_items=(), casting: dict | None = None) -> tuple[dict, list[str]]:
    t = SCENE_TEMPLATES[key]
    notes: list[str] = []
    cast = [dict(c) for c in t["cast"]]
    items = list(t["items"])
    state = patient_state if patient_state in PATIENT_STATES else ""
    for trig in triggers or []:
        spec = t.get("triggers", {}).get(trig)
        if not spec:
            continue
        cast += [dict(c) for c in spec.get("cast", [])]
        items += [i for i in spec.get("items", []) if i not in items]
        state = state or spec.get("patient_state", "")
    if casting is not None:
        kept = []
        for c in cast:
            if c["role"] == "patient" or casting.get(c["role"]):
                kept.append(c)
            else:
                notes.append(f"模板角色 {c['role']} 没有选角，已从画面去掉")
        cast = kept
    for c in cast:
        if c["role"] == "patient" and state:
            c["pose"] = state
        extra = _clean((cast_actions or {}).get(c["role"], ""), 25)
        if extra:
            c["action"] = extra
    items += [i for i in extra_items if i not in items]
    shot = {
        "style": t["style"], "location": t["location"], "camera": t["camera"],
        "action": _clean(action, MAX_ACTION) or t["action"],
        "cast": cast, "items": items,
        "must_show": list(t.get("must_show", [])) + list(t.get("notes", [])),
        "must_not": list(t.get("must_not", [])),
        "template": key,
    }
    if t.get("scene_state"):
        shot["scene_state"] = t["scene_state"]
    return shot, notes


def validate_intake(intake: dict) -> None:
    problems = []
    if intake.get("schema") not in (SCHEMA, None):
        problems.append(f"schema 应为 {SCHEMA}")
    for k in ("case_code", "patient", "nodes"):
        if not intake.get(k):
            problems.append(f"缺少字段 {k}")
    keys = set()
    for n in intake.get("nodes", []):
        if not n.get("key") or not n.get("name"):
            problems.append("每个节点都要有 key 和 name")
        if n.get("phase") not in PHASES:
            problems.append(f"节点 {n.get('key')} 的 phase 应为 术前/术中/术后")
        if n.get("key") in keys:
            problems.append(f"节点 key 重复：{n.get('key')}")
        keys.add(n.get("key"))
    if problems:
        raise ValidationError({"intake": problems})


def build_card(intake: dict, *, use_llm: bool = True) -> tuple[dict, dict]:
    """Returns (case card, report). The report lists every choice and every substitution for the reviewer."""
    validate_intake(intake)
    surgery_type = intake.get("surgery_type") or ""
    if surgery_type and not TopicType.objects.filter(code=surgery_type).exists():
        raise ValidationError({"surgery_type": f"未知的手术类型：{surgery_type}"})
    if not surgery_type:
        first = TopicType.objects.order_by("id").first()
        surgery_type = first.code if first else ""

    report: dict = {"planner": "", "patient": {}, "casting_notes": [], "shots": [], "missing": [], "dropped": []}
    p = dict(intake["patient"])
    pool = pool_code(p)
    pool_asset = Asset.objects.filter(code=pool, parent=None, scope=Asset.Scope.GLOBAL).first()
    report["patient"] = {"pool": pool, "found": bool(pool_asset), "locked": bool(pool_asset and pool_asset.status == Asset.Status.LOCKED)}
    casting, report["casting_notes"] = cast_staff(intake.get("staff", {}))
    casting["patient"] = pool

    items = item_catalog(surgery_type)
    plan = None
    if use_llm and llm.available():
        try:
            plan = llm_plan(intake, items)
            report["planner"] = "deepseek"
        except llm.LLMError as exc:
            report["planner"] = f"keywords（DeepSeek 失败：{exc}）"
    if plan is None:
        plan = fallback_plan(intake)
        report["planner"] = report["planner"] or "keywords"
    by_key = {n.get("key"): n for n in plan.get("nodes", []) if isinstance(n, dict)}

    def pick(choice: dict, text: str, phase: str) -> str:
        key = choice.get("template")
        if key in SCENE_TEMPLATES:
            return key
        if key:
            report["dropped"].append(f"未知模板 {key}，改用关键词匹配")
        return keyword_template(text, phase)

    def extras(choice: dict, where: str) -> list[str]:
        out = []
        for code in (choice.get("extra_items") or [])[:MAX_EXTRA_ITEMS]:
            if code in items:
                out.append(code)
            else:
                report["dropped"].append(f"{where}：器械 {code} 不在素材库，已去掉")
        for m in choice.get("missing") or []:
            report["missing"].append(f"{where}：{_clean(m, 60)}")
        return out

    nodes, counters = [], {ph: 0 for ph in PHASES}
    used_states = set()
    for n in intake["nodes"]:
        phase = n["phase"]
        counters[phase] += 1
        ndir = f"{PHASE_DIR[phase]}/{counters[phase]}-{_slug(n['name'], n['key'])}"
        choice = by_key.get(n["key"], {})
        node_text = f"{n['name']} {n.get('record', '')}"
        nkey = pick(choice, node_text, phase)
        nshot, notes = shot_from_template(nkey, action=choice.get("action", ""), casting=casting)
        report["dropped"] += [f"{n['key']}：{x}" for x in notes]
        qchoices = {q.get("number"): q for q in choice.get("questions", []) if isinstance(q, dict)}
        questions = []
        for q in n.get("questions", []):
            num = q.get("number")
            qc = qchoices.get(num, {})
            where = f"第 {num} 题"
            qkey = pick(qc, f"{q.get('text', '')} {node_text}", phase)
            state = qc.get("patient_state", "")
            if state and state not in PATIENT_STATES:
                report["dropped"].append(f"{where}：未知患者状态 {state}，用模板默认")
                state = ""
            qshot, notes = shot_from_template(
                qkey, action=qc.get("action", ""), cast_actions=qc.get("cast_actions") or {}, patient_state=state,
                triggers=qc.get("triggers") or [], extra_items=extras(qc, where), casting=casting)
            report["dropped"] += [f"{where}：{x}" for x in notes]
            title = _slug(qc.get("short_title") or q.get("short_title") or q.get("text", ""), f"q{num}")
            num_part = f"q{int(num):02d}" if str(num).isdigit() else f"q{num}"
            questions.append({"number": num, "text": q.get("text", ""), "target_dir": f"{ndir}/{num_part}-{title}",
                              "shot": qshot, "context": q.get("context", "")})
            report["shots"].append({"node": n["key"], "number": num, "template": qkey,
                                    "template_name": SCENE_TEMPLATES[qkey]["name"], "action": qshot["action"],
                                    "reason": _clean(qc.get("reason", ""), 80)})
            used_states |= {c["pose"] for c in qshot["cast"] if c["role"] == "patient"}
        used_states |= {c["pose"] for c in nshot["cast"] if c["role"] == "patient"}
        nodes.append({"key": n["key"], "phase": phase, "name": n["name"], "scene_key": nkey, "target_dir": ndir,
                      "description": n.get("record", ""), "shot": nshot, "questions": questions})

    card = {
        "schema": CARD_SCHEMA,
        "case_code": intake["case_code"],
        "title": intake.get("title") or intake.get("surgery") or intake["case_code"],
        "surgery": intake.get("surgery", ""),
        "surgery_type": surgery_type,
        "source": {"derived_from": [SCHEMA], "planner": report["planner"]},
        "patient": {
            "pool": pool, "sex": p.get("sex", ""), "age": p.get("age"), "height_cm": p.get("height_cm"),
            "weight_kg": p.get("weight_kg"), "build": p.get("build", ""), "surgical_site": p.get("surgical_site", ""),
            "states": [{"key": k, **{f: PATIENT_STATES[k][f] for f in ("name", "description", "correctness_notes") if f in PATIENT_STATES[k]}}
                       for k in PATIENT_STATES if k in used_states],
        },
        "casting": casting,
        "kit": {"base": surgery_type, "add": [], "remove": []},
        "nodes": nodes,
    }
    return card, report
