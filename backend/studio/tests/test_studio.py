import io
import json
import shutil
import tempfile
from pathlib import Path

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from studio.models import Asset, Candidate, Case, GenerationBatch, LibraryImage, NodeShot, ReviewAnnotation, TopicType
from studio.providers import registry
from studio.providers.mock import MockProvider
from studio.services import locking, prompt_builder, runner
from studio.services.exporter import export_case
from studio.services.importer import import_case, import_game_images
from studio.services.planner import plan_shot
from studio.services.resolver import resolve
from studio.services.seed import seed_defaults

TMP_MEDIA = tempfile.mkdtemp(prefix="mf-test-media-")


def png_bytes(color=(200, 100, 50), size=(64, 48)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


def make_fake_game(root: Path, case_code="demo-case"):
    """Minimal healthcaregame layout: published case.js, case.json, scene pictures, a real-photo folder."""
    scenes = root / "anesthesia-game" / "assets" / "scenes" / case_code
    node_pre = "1-术前/1-病例浏览与床旁访视"
    node_op = "2-术中/1-第二次低血压"
    case_js = {
        "id": case_code, "surgery": "右半肝切除", "notice": [["性别 / 年龄", "男 / 56 岁"], ["身高 / 体重", "175 cm / 58 kg"]],
        "preop": {"stages": [{"number": 1, "scene": "ward", "text": "访视重点？", "imageDirs": [
            f"assets/scenes/{case_code}/{node_pre}/q01-访视", f"assets/scenes/{case_code}/{node_pre}"]}]},
        "stages": [{"id": "shock-n2", "name": "第二次低血压", "intro": "肝创面渗血", "imageDirs": [f"assets/scenes/{case_code}/{node_op}"],
                    "questions": [{"number": 2, "text": "诊断？", "context": "18:25 血气 pH 7.16", "imageDirs": [f"assets/scenes/{case_code}/{node_op}/q02-诊断"]}]}],
        "review": None,
    }
    js_dir = root / "anesthesia-game" / "cases" / case_code
    js_dir.mkdir(parents=True)
    (js_dir / "case.js").write_text("/* generated */\nwindow.CASE_DATA = " + json.dumps(case_js, ensure_ascii=False) + ";\n", encoding="utf-8")
    cj = root / "cases" / case_code
    cj.mkdir(parents=True)
    (cj / "case.json").write_text(json.dumps({"nodes": [
        {"id": "n1", "phase": "术前", "name": "病例浏览与床旁访视", "scene": "病房床旁。患者男性，消瘦。", "scene_key": "ward"},
        {"id": "n2", "phase": "术中", "name": "第二次低血压", "scene": "肝创面渗血", "scene_key": "shock"},
    ]}, ensure_ascii=False), encoding="utf-8")
    for rel, color in [(f"{node_pre}/ward.png", (10, 10, 10)), (f"{node_op}/shock.png", (20, 20, 20)),
                       (f"{node_op}/q02-诊断/q02-a.png", (30, 30, 30)), (f"{node_op}/q02-诊断/dup.png", (30, 30, 30)),
                       ("现实场景实拍图/real.jpg", (40, 40, 40))]:
        p = scenes / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(png_bytes(color))
    (scenes / f"{node_op}/._shock.png").write_bytes(b"\x00\x05mac-metadata")
    hands = root / "anesthesia-game" / "assets" / "hands"
    hands.mkdir(parents=True)
    (hands / "entry-left.webp").write_bytes(png_bytes((50, 50, 50)))
    return root


@override_settings(MEDIA_ROOT=TMP_MEDIA, TASK_RUNNER="sync", GENERATION_MAX_RETRIES=1, API_TOKEN="")
class StudioTestBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TMP_MEDIA, ignore_errors=True)

    def setUp(self):
        seed_defaults()
        self.topic = TopicType.objects.get(code="open-hepatobiliary")
        self.game = make_fake_game(Path(tempfile.mkdtemp(prefix="mf-game-")))
        self.case, self.import_stats = import_case(self.game, "demo-case", self.topic)
        for s in self.case.shots.all():
            plan_shot(s)

    def tearDown(self):
        shutil.rmtree(self.game, ignore_errors=True)

    def lock_generated(self, asset: Asset) -> Asset:
        batch = runner.start_asset_generation(asset, n=1)
        cand = batch.candidates.get(status=Candidate.Status.OK)
        return locking.lock_asset_candidate(cand)

    def shock_question(self) -> NodeShot:
        return self.case.shots.get(question_number=2)


class SeedAndImportTests(StudioTestBase):
    def test_seed_is_idempotent(self):
        before = Asset.objects.count()
        seed_defaults()
        self.assertEqual(Asset.objects.count(), before)

    def test_import_maps_game_folders_and_creates_patient_states(self):
        dirs = set(self.case.shots.values_list("target_dir", flat=True))
        self.assertEqual(dirs, {
            "1-术前/1-病例浏览与床旁访视", "1-术前/1-病例浏览与床旁访视/q01-访视",
            "2-术中/1-第二次低血压", "2-术中/1-第二次低血压/q02-诊断",
        })
        q2 = self.shock_question()
        self.assertEqual(q2.scene_key, "shock")
        self.assertIn("血气", q2.description)
        self.assertEqual(self.case.patient_summary.split("，")[0], "男性")
        self.assertTrue(Asset.objects.filter(scope="case", case=self.case, code="patient", variant_label="or_intubated").exists())
        # importing again updates instead of duplicating
        _, stats = import_case(self.game, "demo-case", self.topic)
        self.assertEqual(stats["shots_created"], 0)

    def test_library_import_skips_real_photos_metadata_and_duplicates(self):
        stats = import_game_images(self.game, "demo-case")
        self.assertEqual(stats["skipped_real_photos"], 1)
        self.assertEqual(stats["added"], 4)  # ward, shock, q02-a (dup.png is the same bytes), hand overlay
        self.assertEqual(stats["duplicates"], 1)
        self.assertFalse(LibraryImage.objects.filter(source_path__contains="实拍").exists())
        q = LibraryImage.objects.get(target_dir="2-术中/1-第二次低血压/q02-诊断")
        self.assertEqual((q.phase, q.question_number), ("术中", 2))
        self.assertTrue(LibraryImage.objects.filter(kind="overlay").exists())


class ResolverPlannerTests(StudioTestBase):
    def test_case_asset_shadows_global_and_variant_falls_back(self):
        override = Asset.objects.create(code="anes_doctor", name="本例麻醉医生（女）", asset_type="character",
                                        scope="case", case=self.case)
        self.assertEqual(resolve("anes_doctor", "", self.case).asset, override)
        self.assertEqual(resolve("anes_doctor", "", None).asset.scope, "global")
        r = resolve("surgeon_main", "smiling", self.case)
        self.assertTrue(r.found)
        self.assertFalse(r.exact_variant)

    def test_plan_uses_topic_template_keywords_and_correctness_notes(self):
        shot = self.shock_question()
        codes = [(r["code"], r["variant"]) for r in shot.reference_plan]
        self.assertEqual(codes[0], ("or_standard", "in_surgery"))
        self.assertIn(("patient", "or_intubated"), codes)
        self.assertIn(("field_open_ruq", "oozing"), codes)
        self.assertIn(("blood_gas_analyzer", ""), codes)  # from the 血气 keyword rule
        self.assertTrue(any("口角" in c for c in shot.checklist))
        self.assertTrue(all(r["index"] is None for r in shot.reference_plan))  # nothing locked yet

    def test_locked_assets_get_reference_numbers_and_prompt(self):
        or_room = Asset.objects.get(code="or_standard", variant_label="")
        self.lock_generated(or_room)
        in_surgery = Asset.objects.get(code="or_standard", variant_label="in_surgery")
        self.lock_generated(in_surgery)  # variant generated by editing the locked parent
        shot = plan_shot(self.shock_question())
        first = shot.reference_plan[0]
        self.assertEqual((first["status"], first["index"]), ("ready", 1))
        built = prompt_builder.build_cg_prompt(shot)
        self.assertIn("参考图 1：标准手术室 · 手术中", built.prompt)
        self.assertIn("左上角约 30%", built.prompt)
        self.assertEqual(built.params["width"], 1672)


class GenerationTests(StudioTestBase):
    def test_character_generation_produces_transparent_and_lock_bumps_version(self):
        patient = Asset.objects.get(code="patient", variant_label="", case=self.case)
        runner.start_asset_generation(patient, n=2)
        cands = list(patient.candidates.all())
        self.assertEqual([c.status for c in cands], ["ok", "ok"])
        self.assertTrue(all(c.transparent_image for c in cands))
        alpha = Image.open(cands[0].transparent_image.path)
        self.assertEqual(alpha.mode, "RGBA")
        self.assertEqual(alpha.getpixel((2, 2))[3], 0)  # studio background keyed out
        locked = locking.lock_asset_candidate(cands[0])
        self.assertEqual((locked.status, locked.version), ("locked", 1))
        self.assertTrue(locked.anchor_transparent)

    def test_variant_requires_locked_parent(self):
        v = Asset.objects.get(code="patient", variant_label="or_intubated", case=self.case)
        with self.assertRaises(ValidationError):
            runner.start_asset_generation(v)

    def _batch(self, **params):
        built = prompt_builder.BuiltPrompt(prompt="test", params={"width": 64, "height": 48, **params})
        asset = Asset.objects.get(code="gauze", scope="global")
        return runner._make_batch(GenerationBatch.Kind.ASSET, built, n=4, provider_name="mock", asset=asset)

    def test_one_failing_image_does_not_lose_the_batch(self):
        batch = self._batch(mock_fail_indices=[1])
        batch.refresh_from_db()
        statuses = list(batch.candidates.order_by("index").values_list("status", flat=True))
        self.assertEqual(statuses, ["ok", "failed", "ok", "ok"])
        self.assertEqual((batch.status, batch.progress), ("partial", 4))
        self.assertIn("mock failure", batch.candidates.get(index=1).error)

    def test_retry_recovers_transient_failure(self):
        batch = self._batch(mock_fail_indices=[0], mock_fail_attempts=1)
        batch.refresh_from_db()
        c0 = batch.candidates.get(index=0)
        self.assertEqual((c0.status, c0.attempts, batch.status), ("ok", 2, "done"))

    def test_external_provider_refuses_unreviewed_library_images(self):
        class External(MockProvider):
            name = "external-test"
            external = True

        registry._FACTORIES["external-test"] = External
        try:
            lib = LibraryImage(title="实拍", sha256="x" * 64, privacy_status=LibraryImage.Privacy.NEEDS_REVIEW)
            lib.image.save("real.png", ContentFile(png_bytes()), save=False)
            lib.save()
            asset = Asset.objects.get(code="hemostat")
            asset.references.add(lib)
            with self.assertRaises(ValidationError):
                runner.start_asset_generation(asset, provider="external-test")
            runner.start_asset_generation(asset, provider="mock")  # local provider is fine
        finally:
            registry._FACTORIES.pop("external-test")

    def test_cg_region_edit_lock_stale_and_export(self):
        or_room = Asset.objects.get(code="or_standard", variant_label="")
        self.lock_generated(or_room)
        shot = plan_shot(self.shock_question())
        runner.start_cg_generation(shot, n=2)
        cand = shot.candidates.filter(status="ok").first()
        self.assertEqual((cand.width, cand.height), (1672, 941))
        ann = ReviewAnnotation.objects.create(candidate=cand, x=0.4, y=0.3, w=0.2, h=0.2, issue_type="airway", note="导管位置错误")
        edit_batch = runner.start_region_edit(cand)
        edit_batch.refresh_from_db()
        self.assertEqual(edit_batch.status, "done")
        self.assertEqual(edit_batch.base_candidate_id, cand.id)
        self.assertIn("导管位置错误", edit_batch.prompt)
        ann.refresh_from_db()
        self.assertTrue(ann.resolved)
        edited = edit_batch.candidates.get()
        locking.set_shot_candidate_locked(edited, True)
        shot.refresh_from_db()
        self.assertEqual(shot.status, "locked")

        root = Path(tempfile.mkdtemp(prefix="mf-export-"))
        try:
            target = root / "demo-case" / "2-术中" / "1-第二次低血压" / "q02-诊断"
            target.mkdir(parents=True)
            (target / "hand-made.png").write_bytes(png_bytes())
            (target / "mf-999-1.webp").write_bytes(b"old export")
            result = export_case(self.case, root)
            self.assertEqual(len(result["written"]), 1)
            names = sorted(p.name for p in target.iterdir())
            self.assertIn("hand-made.png", names)  # never touched
            self.assertNotIn("mf-999-1.webp", names)  # our stale export removed
            self.assertIn("manga-factory.md", names)
            out = Image.open(next(target.glob("mf-*.webp")))
            self.assertEqual(out.size, (1672, 941))
            self.assertTrue((root / "demo-case" / "manga-factory-manifest.json").exists())
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_relocking_referenced_asset_marks_locked_shot_stale(self):
        room = Asset.objects.get(code="or_standard", variant_label="")
        self.lock_generated(room)
        in_surgery = Asset.objects.get(code="or_standard", variant_label="in_surgery")
        self.lock_generated(in_surgery)
        shot = plan_shot(self.shock_question())
        runner.start_cg_generation(shot, n=1)
        locking.set_shot_candidate_locked(shot.candidates.get(), True)
        self.lock_generated(Asset.objects.get(pk=in_surgery.pk))  # v2
        shot.refresh_from_db()
        self.assertTrue(shot.stale)


@override_settings(MEDIA_ROOT=TMP_MEDIA, TASK_RUNNER="sync", API_TOKEN="")
class ApiTests(StudioTestBase):
    def test_api_flow(self):
        api = APIClient()
        self.assertEqual(api.get("/api/overview/").status_code, 200)
        shot = self.shock_question()
        r = api.post(f"/api/shots/{shot.id}/generate/", {"n": 1}, format="json")
        self.assertEqual(r.status_code, 202, r.content)
        batch_id = r.json()["id"]
        self.assertEqual(api.get(f"/api/batches/{batch_id}/").json()["status"], "done")
        cand = api.get(f"/api/shots/{shot.id}/candidates/").json()[0]
        r = api.post(f"/api/candidates/{cand['id']}/annotations/", {"x": 0.1, "y": 0.1, "w": 0.2, "h": 0.2, "issue_type": "wound", "note": "要展示伤口"}, format="json")
        self.assertEqual(r.status_code, 201)
        self.assertEqual(api.post(f"/api/candidates/{cand['id']}/annotations/", {"x": 2, "y": 0, "w": 0.1, "h": 0.1}, format="json").status_code, 400)
        r = api.post(f"/api/candidates/{cand['id']}/lock/", {"locked": True}, format="json")
        self.assertEqual(r.json()["shot"]["status"], "locked")
        r = api.patch(f"/api/shots/{shot.id}/", {"spec": {**shot.spec, "items": [{"code": "hemostat"}]}}, format="json")
        self.assertEqual([x["code"] for x in r.json()["reference_plan"] if x["role"] == "item"], ["hemostat"])
        self.assertEqual(api.get("/").status_code, 200)

    def test_library_upload_dedup_and_real_photo_needs_review(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        api = APIClient()
        f = SimpleUploadedFile("photo.png", png_bytes((1, 2, 3)), content_type="image/png")
        r = api.post("/api/library/", {"image": f, "source": "real_photo"}, format="multipart")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["privacy_status"], "needs_review")
        f2 = SimpleUploadedFile("again.png", png_bytes((1, 2, 3)), content_type="image/png")
        self.assertEqual(api.post("/api/library/", {"image": f2}, format="multipart").status_code, 200)

    @override_settings(API_TOKEN="secret")
    def test_token_required_when_configured(self):
        api = APIClient()
        self.assertIn(api.get("/api/overview/").status_code, (401, 403))
        api.credentials(HTTP_AUTHORIZATION="Bearer secret")
        self.assertEqual(api.get("/api/overview/").status_code, 200)
