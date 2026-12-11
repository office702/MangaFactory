"""Surgery record intake -> case card (templates + DeepSeek, mocked), pool patients, pose fallback, comment revise."""
import json
import shutil
import tempfile
from pathlib import Path
from unittest import mock

from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from studio.models import Asset, Candidate, GenerationBatch
from studio.scene_templates import SCENE_TEMPLATES
from studio.services import intake as I
from studio.services import runner
from studio.services.cardimport import import_case_card
from studio.services.planner import resolve_first
from studio.services.seed import seed_defaults

REPO = Path(__file__).resolve().parents[3]
TMP_MEDIA = tempfile.mkdtemp(prefix="mf-test-intake-")


def sample_intake(**over):
    data = json.loads((REPO / "cases" / "lmx-liver" / "intake-sample.json").read_text(encoding="utf-8"))
    data.update(over)
    return data


@override_settings(MEDIA_ROOT=TMP_MEDIA, TASK_RUNNER="sync", GENERATION_MAX_RETRIES=1, API_TOKEN="", DEEPSEEK_API_KEY="")
class IntakeTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        seed_defaults()

    def test_pool_code_from_sex_age_and_build_or_bmi(self):
        self.assertEqual(I.pool_code({"sex": "男", "age": 56, "build": "消瘦，营养不良"}), "pt_m_mid_thin")
        self.assertEqual(I.pool_code({"sex": "女", "age": 6}), "pt_f_child_avg")
        self.assertEqual(I.pool_code({"sex": "女", "age": 72, "height_cm": 160, "weight_kg": 80}), "pt_f_old_heavy")
        self.assertEqual(I.pool_code({"sex": "男", "age": 30, "height_cm": 180, "weight_kg": 55}), "pt_m_young_thin")
        self.assertTrue(Asset.objects.filter(code="pt_f_old_heavy", parent=None, scope="global").exists())

    def test_keyword_plan_builds_a_valid_card_and_casts_named_doctor(self):
        Asset.objects.create(code="actor_gao_fei", name="高飞（主麻医生）", asset_type="character",
                             category="anesthesiologist", scope="global")
        card, report = I.build_card(sample_intake(), use_llm=True)  # no key in tests -> keywords
        self.assertEqual(report["planner"], "keywords")
        self.assertEqual(card["casting"]["anesthesiologist"], "actor_gao_fei")
        self.assertEqual(card["casting"]["patient"], "pt_m_mid_thin")
        self.assertEqual(sum(len(n["questions"]) for n in card["nodes"]), 16)
        q1 = card["nodes"][0]["questions"][0]
        self.assertEqual(q1["shot"]["template"], "ward_visit")
        self.assertTrue(q1["target_dir"].startswith("1-术前/1-"))
        self.assertIn("coat_chart|chart", [c["pose"] for c in q1["shot"]["cast"]])
        # every state a shot uses is declared on the patient
        used = {c["pose"] for n in card["nodes"] for s in [n["shot"], *[q["shot"] for q in n["questions"]]]
                for c in s["cast"] if c["role"] == "patient"}
        self.assertEqual(used, {s["key"] for s in card["patient"]["states"]})

    def test_unknown_doctor_is_reported_and_default_actor_kept(self):
        card, report = I.build_card(sample_intake(staff={"anesthesiologist": "不存在的医生"}), use_llm=False)
        self.assertEqual(card["casting"]["anesthesiologist"], I.DEFAULT_CASTING["anesthesiologist"])
        self.assertTrue(any("不存在的医生" in n for n in report["casting_notes"]))

    def test_llm_choices_are_validated_against_templates_and_library(self):
        plan = {"nodes": [{"key": "n1", "template": "ward_visit", "action": "节点画面", "questions": [
            {"number": 1, "short_title": "访视重点", "template": "ward_visit", "action": "医生与患者交流" * 20,
             "cast_actions": {"anesthesiologist": "检查张口度", "ghost": "不该出现"},
             "patient_state": "or_flying", "triggers": ["family_present", "monitored"],
             "extra_items": ["stethoscope", "laser_sword"], "missing": ["床头呼叫器"], "reason": "访视"},
            {"number": 2, "template": "no_such_template", "action": "看报告"},
        ]}]}
        with mock.patch.object(I.llm, "available", return_value=True), mock.patch.object(I.llm, "chat_json", return_value=plan):
            card, report = I.build_card(sample_intake(), use_llm=True)
        self.assertEqual(report["planner"], "deepseek")
        q1, q2 = card["nodes"][0]["questions"][:2]
        self.assertLessEqual(len(q1["shot"]["action"]), I.MAX_ACTION)
        self.assertIn("stethoscope", q1["shot"]["items"])
        self.assertIn("patient_monitor", q1["shot"]["items"])  # trigger "monitored"
        self.assertNotIn("laser_sword", q1["shot"]["items"])
        roles = [c["role"] for c in q1["shot"]["cast"]]
        self.assertNotIn("family", roles)  # no family actor cast -> dropped, reported
        self.assertNotIn("ghost", roles)
        anes = next(c for c in q1["shot"]["cast"] if c["role"] == "anesthesiologist")
        self.assertEqual(anes["action"], "检查张口度")
        patient = next(c for c in q1["shot"]["cast"] if c["role"] == "patient")
        self.assertEqual(patient["pose"], "ward_awake")  # unknown state ignored
        self.assertIn(q2["shot"]["template"], SCENE_TEMPLATES)
        self.assertTrue(q1["target_dir"].endswith("q01-访视重点"))
        joined = " ".join(report["dropped"] + report["missing"])
        for word in ("laser_sword", "or_flying", "no_such_template", "family", "床头呼叫器"):
            self.assertIn(word, joined)

    def test_llm_failure_falls_back_to_keywords(self):
        with mock.patch.object(I.llm, "available", return_value=True), \
                mock.patch.object(I.llm, "chat_json", side_effect=I.llm.LLMError("boom")):
            card, report = I.build_card(sample_intake(), use_llm=True)
        self.assertIn("boom", report["planner"])
        self.assertEqual(len(card["nodes"]), 8)

    def test_card_with_pool_patient_creates_shared_global_states(self):
        card, _ = I.build_card(sample_intake(), use_llm=False)
        case, stats = import_case_card(card)
        pool = Asset.objects.get(code="pt_m_mid_thin", parent=None, scope="global")
        states = set(pool.variants.values_list("variant_label", flat=True))
        self.assertEqual(states, {s["key"] for s in card["patient"]["states"]})
        self.assertFalse(Asset.objects.filter(case=case, category="patient").exists())
        q1 = case.shots.get(question_number=1)
        row = next(r for r in q1.reference_plan if r["cast_role"] == "patient")
        self.assertEqual((row["code"], row["variant"], row["exact_variant"]), ("pt_m_mid_thin", "ward_awake", True))
        # a second case with a patient of the same kind reuses those states
        card2, _ = I.build_card(sample_intake(case_code="another-case"), use_llm=False)
        _, stats2 = import_case_card(card2)
        self.assertEqual(stats2["case_assets_created"], 0)

    def test_plan_intake_api_and_import(self):
        api = APIClient()
        r = api.post("/api/cases/plan-intake/", {"intake": sample_intake(), "use_llm": False, "import": True}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.data["case"]["code"], "lmx-liver-ai")
        self.assertEqual(r.data["stats"]["shots_created"], 24)
        bad = api.post("/api/cases/plan-intake/", {"intake": {"case_code": "x", "patient": {}, "nodes": [{"key": "a"}]}}, format="json")
        self.assertEqual(bad.status_code, 400)


@override_settings(MEDIA_ROOT=TMP_MEDIA, TASK_RUNNER="sync", GENERATION_MAX_RETRIES=1, API_TOKEN="", DEEPSEEK_API_KEY="")
class PoseFallbackAndReviseTests(TestCase):
    def setUp(self):
        seed_defaults()

    def test_coat_pose_falls_back_to_scrubs_pose(self):
        res = resolve_first("actor_zhang_wei", "coat_talking|talking", None)
        self.assertEqual((res.variant, res.exact_variant), ("talking", True))
        Asset.objects.create(code="actor_zhang_wei", variant_label="coat_talking", name="白大褂交谈", asset_type="character",
                             category="anesthesiologist", scope="global",
                             parent=Asset.objects.get(code="actor_zhang_wei", variant_label="", scope="global"))
        res = resolve_first("actor_zhang_wei", "coat_talking|talking", None)
        self.assertEqual((res.variant, res.exact_variant), ("coat_talking", True))

    def _candidate(self) -> Candidate:
        asset = Asset.objects.get(code="clipboard", variant_label="", scope="global")
        batch = runner.start_asset_generation(asset, n=1)
        return batch.candidates.get(status=Candidate.Status.OK)

    def test_comment_without_llm_becomes_local_edit(self):
        cand = self._candidate()
        r = APIClient().post(f"/api/candidates/{cand.id}/revise/", {"comment": "夹子颜色太暗"}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        self.assertEqual(r.data["refined"]["mode"], "edit")
        batch = GenerationBatch.objects.get(pk=r.data["batch"]["id"])
        self.assertEqual(batch.kind, GenerationBatch.Kind.EDIT)
        self.assertIn("夹子颜色太暗", batch.prompt)
        self.assertEqual(batch.params["_comment"], "夹子颜色太暗")

    def test_llm_can_ask_for_a_redraw_from_the_original_prompt(self):
        from studio.services import revise as R

        cand = self._candidate()
        edit = R.revise(cand, "小改", n=1)[1].candidates.get()  # an edit on top of the picture
        out = {"instruction": "保持画面其余部分不变；病历夹换成正面视角", "mode": "regenerate", "summary": "视角不对"}
        with mock.patch.object(R.llm, "available", return_value=True), mock.patch.object(R.llm, "chat_json", return_value=out):
            refined, batch = R.revise(edit, "角度不对，重画", n=1)
        self.assertEqual(refined["summary"], "视角不对")
        self.assertEqual(batch.kind, GenerationBatch.Kind.ASSET)
        self.assertTrue(batch.prompt.startswith(cand.batch.prompt.rstrip("。")))
        self.assertIn("审核意见（必须改正）：保持画面其余部分不变；病历夹换成正面视角", batch.prompt)
