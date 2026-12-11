"""Reviewer comment on a picture -> precise fix -> new candidates.

The reviewer writes in their own words ("口罩是挂耳的，应该绑带；患者看起来太胖"). DeepSeek rewrites it into
an edit instruction that keeps everything else, using the picture's own prompt and checklist as context,
and decides whether a local edit is enough or the picture must be redrawn. Without a key the comment is
used as the instruction as is (local edit).
"""
from __future__ import annotations

from rest_framework.exceptions import ValidationError

from ..models import Candidate, GenerationBatch
from . import llm, runner

SYSTEM = """你是临床教学插画的审图助手。审核医生对一张生成的写实临床照片留了修改意见。
请把意见改写成给图像编辑模型的精确修改指令，并判断修改方式。

规则：
1. instruction：中文，具体到哪个人/物、改成什么样；必须先写「保持画面其余部分不变」，再逐条写修改点；
   不新增素材里没有的人或物，不加任何文字、数字或标志；与临床要求冲突时以临床要求为准。
2. mode：只改局部（某个物品、手、口罩、表情、颜色、位置微调、多余物体去掉等）填 "edit"；
   人物数量或身份不对、场景不对、整体构图或机位要大改时填 "regenerate"。
3. summary：一句话复述你理解的问题（给审核医生确认）。

只输出 JSON：{"instruction":"..","mode":"edit 或 regenerate","summary":".."}"""


def refine_comment(candidate: Candidate, comment: str) -> dict:
    comment = (comment or "").strip()
    if not comment:
        raise ValidationError({"comment": "请填写修改意见"})
    if not llm.available():
        return {"instruction": comment, "mode": "edit", "summary": comment, "by": "comment"}
    checklist = (candidate.shot.checklist if candidate.shot_id else []) or []
    user = "\n".join([
        "【这张图的生成提示词】", _origin_batch(candidate).prompt[:3000],
        "", "【临床核对要求】", "\n".join(f"- {c}" for c in checklist[:40]) or "（无）",
        "", "【审核意见】", comment,
    ])
    try:
        out = llm.chat_json(SYSTEM, user, temperature=0.2, max_tokens=1200)
    except llm.LLMError as exc:
        return {"instruction": comment, "mode": "edit", "summary": comment, "by": f"comment（DeepSeek 失败：{exc}）"}
    mode = out.get("mode") if out.get("mode") in ("edit", "regenerate") else "edit"
    return {"instruction": str(out.get("instruction") or comment)[:1500], "mode": mode,
            "summary": str(out.get("summary") or "")[:300], "by": "deepseek"}


def _origin_batch(candidate: Candidate) -> GenerationBatch:
    """The generation a picture came from, skipping edits made on top of it (their prompt is only the fix)."""
    batch = candidate.batch
    for _ in range(20):
        if batch.kind != GenerationBatch.Kind.EDIT or batch.base_candidate is None:
            break
        batch = batch.base_candidate.batch
    return batch


def revise(candidate: Candidate, comment: str, *, n: int = 1, provider: str | None = None, mode: str = "") -> tuple[dict, GenerationBatch]:
    if candidate.status != Candidate.Status.OK or not candidate.image:
        raise ValidationError("只能修改生成成功的候选图")
    refined = refine_comment(candidate, comment)
    if mode in ("edit", "regenerate"):
        refined["mode"] = mode  # the reviewer overrides the model's choice
    if refined["mode"] == "regenerate":
        prompt = _origin_batch(candidate).prompt.rstrip("。") + "。审核意见（必须改正）：" + refined["instruction"]
        if candidate.shot_id:
            batch = runner.start_cg_generation(candidate.shot, n=n, provider=provider, prompt_override=prompt)
        else:
            batch = runner.start_asset_generation(candidate.asset, n=n, provider=provider, prompt_override=prompt)
    else:
        batch = runner.start_region_edit(candidate, instruction=refined["instruction"], n=n, provider=provider)
    GenerationBatch.objects.filter(pk=batch.pk).update(params={**batch.params, "_comment": comment, "_refined": refined})
    batch.refresh_from_db()
    return refined, batch
