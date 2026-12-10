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
from studio.services import locking, prompt_builder, runner, uploads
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
        override = Asset.objects.create(code="actor_zhang_wei", name="本例麻醉医生（女）", asset_type="character",
                                        scope="case", case=self.case)
        self.assertEqual(resolve("actor_zhang_wei", "", self.case).asset, override)
        self.assertEqual(resolve("actor_zhang_wei", "", None).asset.scope, "global")
        r = resolve("actor_wang_jian", "smiling", self.case)
        self.assertTrue(r.found)
        self.assertFalse(r.exact_variant)

    def test_plan_uses_topic_template_keywords_and_correctness_notes(self):
        shot = self.shock_question()
        codes = [(r["code"], r["variant"]) for r in shot.reference_plan]
        self.assertEqual(codes[0], ("or_standard", "in_surgery"))
        self.assertIn(("patient", "or_draped"), codes)
        self.assertIn(("actor_wang_jian", "operating"), codes)  # role surgeon_main via default casting
        self.assertIn(("field_open_ruq", "oozing"), codes)
        self.assertIn(("blood_gas_syringe", ""), codes)  # from the 血气 keyword rule
        self.assertTrue(any("右上腹" in c for c in shot.checklist))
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

    def test_extract_character_from_existing_picture(self):
        import_game_images(self.game, "demo-case")
        lib = LibraryImage.objects.filter(kind="example_cg").first()
        actor = Asset.objects.get(code="actor_zhang_wei", variant_label="operating")
        box = {"x": 0.2, "y": 0.1, "w": 0.4, "h": 0.8}
        res = self.client.post(f"/api/assets/{actor.id}/extract/", {"library_image_id": lib.id, "box": box, "note": "左侧麻醉医生", "n": 1}, content_type="application/json")
        self.assertEqual(res.status_code, 202, res.content)
        batch = GenerationBatch.objects.get(pk=res.json()["id"])
        self.assertEqual((batch.kind, batch.status), ("extract", "done"))
        self.assertIn("左侧麻醉医生", batch.prompt)
        self.assertIn("补全", batch.prompt)
        self.assertEqual(batch.references[0]["kind"], "library")
        cand = batch.candidates.get()
        self.assertEqual((cand.asset_id, cand.width, cand.height), (actor.id, 900, 1200))
        # tiny boxes are rejected
        res = self.client.post(f"/api/assets/{actor.id}/extract/", {"library_image_id": lib.id, "box": {"x": 0, "y": 0, "w": 0.001, "h": 0.5}}, content_type="application/json")
        self.assertEqual(res.status_code, 400)

    def test_extract_refuses_unreviewed_source_for_external_provider(self):
        class External(MockProvider):
            name = "external-test"
            external = True

        registry._FACTORIES["external-test"] = External
        try:
            lib = LibraryImage(title="实拍", sha256="y" * 64, privacy_status=LibraryImage.Privacy.NEEDS_REVIEW)
            lib.image.save("real.png", ContentFile(png_bytes()), save=False)
            lib.save()
            asset = Asset.objects.get(code="hemostat")
            with self.assertRaises(ValidationError):
                runner.start_extraction(asset, lib, provider="external-test")
        finally:
            registry._FACTORIES.pop("external-test")

    def test_upload_finished_pictures_to_shot(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        shot = self.shock_question()
        files = [SimpleUploadedFile(f"done-{i}.png", png_bytes((40 * i, 80, 120), (320, 180)), content_type="image/png") for i in (1, 2)]
        res = self.client.post(f"/api/shots/{shot.id}/upload/", {"images": files})
        self.assertEqual(res.status_code, 201, res.content)
        batch = GenerationBatch.objects.get(pk=res.json()["id"])
        self.assertEqual((batch.kind, batch.status, batch.candidates.filter(status="ok").count()), ("upload", "done", 2))
        shot.refresh_from_db()
        self.assertEqual(shot.status, "reviewing")
        # not a picture -> 400
        bad = SimpleUploadedFile("x.png", b"not an image", content_type="image/png")
        self.assertEqual(self.client.post(f"/api/shots/{shot.id}/upload/", {"images": [bad]}).status_code, 400)

    def test_picture_reused_in_two_game_folders_counts_for_both(self):
        scenes = self.game / "anesthesia-game" / "assets" / "scenes" / "demo-case"
        q = self.shock_question()
        node = self.case.shots.get(target_dir=q.target_dir.rsplit("/", 1)[0])
        src = next((scenes / q.target_dir).glob("*.png"))
        (scenes / node.target_dir / "reused.png").write_bytes(src.read_bytes())
        import_game_images(self.game, "demo-case")
        q_ids = {lib.id for lib in uploads.game_examples(q)}
        node_ids = {lib.id for lib in uploads.game_examples(node)}
        self.assertTrue(q_ids & node_ids, "the shared picture should be offered for both shots")

    def test_manage_nodes_and_relocate_shots(self):
        api = lambda path, body: self.client.post(f"/api/cases/{self.case.id}/{path}/", body, content_type="application/json")
        a = api("add-shot", {"kind": "node", "phase": "术中", "node_name": "拔管"}).json()
        b = api("add-shot", {"kind": "node", "phase": "术中", "node_name": "复苏室"}).json()
        q = api("add-shot", {"kind": "question", "node_order": a["node_order"], "question_number": 20, "question_text": "拔管条件"}).json()
        # rename the node and its folder; the question inside follows
        r = api("update-node", {"node_order": a["node_order"], "node_name": "气管拔管", "rename_folder": True})
        self.assertEqual(r.status_code, 200, r.content)
        q_now = NodeShot.objects.get(pk=q["id"])
        self.assertTrue(q_now.target_dir.startswith(r.json()["node_dir"] + "/"), q_now.target_dir)
        self.assertTrue(r.json()["node_dir"].endswith("-气管拔管"))
        self.assertEqual(q_now.node_name, "气管拔管")
        # move: a is before b in 术中; moving a later swaps their order
        r = api("move-node", {"node_order": a["node_order"], "direction": "down"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(r.json()["node_order"], b["node_order"])
        self.assertEqual(NodeShot.objects.get(pk=b["id"]).node_order, a["node_order"])
        # a is now the last 术中 node: it cannot go further down; b (now first of the two) can
        self.assertEqual(api("move-node", {"node_order": b["node_order"], "direction": "down"}).status_code, 400)
        self.assertEqual(api("move-node", {"node_order": NodeShot.objects.get(pk=b["id"]).node_order, "direction": "down"}).status_code, 200)
        # change phase: folder moves under 3-术后
        order = NodeShot.objects.get(pk=a["id"]).node_order
        r = api("update-node", {"node_order": order, "phase": "术后"})
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["node_dir"].startswith("3-术后/"))
        self.assertEqual(NodeShot.objects.get(pk=q["id"]).phase, "术后")
        # relocate the question into node b and rename its folder (keeps the q20- prefix)
        r = self.client.post(f"/api/shots/{q['id']}/relocate/", {"node_order": NodeShot.objects.get(pk=b["id"]).node_order, "folder": "拔管指征"}, content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(r.json()["target_dir"].endswith("/q20-拔管指征"))
        self.assertEqual(r.json()["node_name"], "复苏室")
        # a node picture cannot be moved into another node
        r = self.client.post(f"/api/shots/{b['id']}/relocate/", {"node_order": NodeShot.objects.get(pk=a["id"]).node_order}, content_type="application/json")
        self.assertEqual(r.status_code, 400)
        # delete node b with its question
        count = self.case.shots.count()
        r = api("delete-node", {"node_order": NodeShot.objects.get(pk=b["id"]).node_order})
        self.assertEqual(r.json()["deleted"], 2)
        self.assertEqual(self.case.shots.count(), count - 2)
        # edit case info
        r = self.client.patch(f"/api/cases/{self.case.id}/", {"title": "新标题", "patient_summary": "女性，40 岁"}, content_type="application/json")
        self.assertEqual((r.status_code, r.json()["title"]), (200, "新标题"))

    def test_add_edit_and_delete_hand_made_shots(self):
        post = lambda body: self.client.post(f"/api/cases/{self.case.id}/add-shot/", body, content_type="application/json")
        before = self.case.shots.count()
        # a new node in 术中, placed after the existing 术中 nodes
        r = post({"kind": "node", "phase": "术中", "node_name": "气管拔管", "scene_key": "icu"})
        self.assertEqual(r.status_code, 201, r.content)
        node = r.json()
        self.assertTrue(node["target_dir"].startswith("2-术中/") and node["target_dir"].endswith("-气管拔管"), node["target_dir"])
        self.assertTrue(node["spec"].get("location"), "spec drafted from the template")
        self.assertTrue(node["draft_url"], "collage drafted right away")
        # a question inside it; the folder name comes from the question text
        r = post({"kind": "question", "node_order": node["node_order"], "question_number": 17, "question_text": "拔管指征有哪些？请说明理由"})
        self.assertEqual(r.status_code, 201, r.content)
        q = r.json()
        self.assertEqual(q["target_dir"], node["target_dir"] + "/q17-拔管指征有哪些")
        self.assertEqual((q["phase"], q["node_name"], q["question_number"]), ("术中", "气管拔管", 17))
        # an extra scene copied from the question keeps its spec
        r = post({"kind": "scene", "node_order": node["node_order"], "folder": "拔管后面罩吸氧", "copy_from": q["id"]})
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["spec"]["camera"], q["spec"]["camera"])
        # same folder twice -> refused
        self.assertEqual(post({"kind": "scene", "node_order": node["node_order"], "folder": "拔管后面罩吸氧"}).status_code, 400)
        self.assertEqual(post({"kind": "question", "node_order": node["node_order"]}).status_code, 400)
        self.assertEqual(self.case.shots.count(), before + 3)
        # structured spec edit re-matches the assets
        spec = {**q["spec"], "characters": [{"role": "patient", "pose": "icu_intubated"}], "items": [{"code": "hemostat"}]}
        r = self.client.patch(f"/api/shots/{q['id']}/", {"spec": spec}, content_type="application/json")
        self.assertEqual(r.status_code, 200, r.content)
        codes = {row["code"] for row in r.json()["reference_plan"]}
        self.assertIn("hemostat", codes)
        # delete (its draft picture goes too)
        draft = NodeShot.objects.get(pk=q["id"]).draft_image.path
        self.assertTrue(Path(draft).exists())
        self.assertEqual(self.client.delete(f"/api/shots/{q['id']}/").status_code, 204)
        self.assertFalse(Path(draft).exists())
        self.assertEqual(self.case.shots.count(), before + 2)

    def test_game_pictures_become_candidates(self):
        import_game_images(self.game, "demo-case")
        q = self.shock_question()
        ex = self.client.get(f"/api/shots/{q.id}/examples/").json()
        self.assertEqual(len(ex), 1)
        self.assertFalse(ex[0]["used_as_candidate"])
        res = self.client.post(f"/api/shots/{q.id}/use-example/", {"library_image_id": ex[0]["id"]}, content_type="application/json")
        self.assertEqual(res.status_code, 201, res.content)
        cand = q.candidates.get()
        self.assertEqual(cand.batch.provider, "healthcaregame")
        self.assertTrue(self.client.get(f"/api/shots/{q.id}/examples/").json()[0]["used_as_candidate"])
        # case-wide: the shot above is skipped, the other folders with pictures are added once
        r1 = self.client.post(f"/api/cases/{self.case.id}/use-game-examples/", {}, content_type="application/json").json()
        r2 = self.client.post(f"/api/cases/{self.case.id}/use-game-examples/", {}, content_type="application/json").json()
        self.assertGreaterEqual(r1["added"], 1)
        self.assertEqual(r2["added"], 0)
        self.assertEqual(q.candidates.count(), 1)

    def test_import_shot_images_by_game_folders(self):
        from django.core.management import call_command

        drop = Path(tempfile.mkdtemp(prefix="mf-shots-"))
        try:
            q = self.shock_question()
            (drop / q.target_dir).mkdir(parents=True)
            (drop / q.target_dir / "final.png").write_bytes(png_bytes((1, 2, 3), (320, 180)))
            (drop / "9-不存在" / "x").mkdir(parents=True)
            (drop / "9-不存在" / "x" / "lost.png").write_bytes(png_bytes())
            out = io.StringIO()
            call_command("import_shot_images", str(drop), case="demo-case", lock=True, stdout=out)
            self.assertIn("已导入并定稿 1 张（1 个画面），对不上的 1 张", out.getvalue())
            q.refresh_from_db()
            self.assertEqual(q.status, "locked")
            r = export_case(self.case)
            self.assertEqual(len(r["written"]), 1)
        finally:
            shutil.rmtree(drop, ignore_errors=True)

    def test_reference_photos_and_seed_sync(self):
        from django.core.management import call_command

        # sync: an edited description reaches the database and flags a redraw; running again changes nothing
        hme = Asset.objects.get(code="hme_filter", variant_label="")
        hme.locked_appearance = "旧描述"
        hme.status = "locked"
        hme.save()
        out = io.StringIO()
        call_command("sync_seed_assets", stdout=out)
        hme.refresh_from_db()
        self.assertIn("绿色", hme.locked_appearance)
        self.assertIn("需重新出图", hme.tags)
        self.assertTrue(Asset.objects.filter(code="face_mask").exists())
        out = io.StringIO()
        call_command("sync_seed_assets", stdout=out)
        self.assertIn("已新建 0 个，已修改 0 个", out.getvalue())
        # a new anchor clears the redraw flag
        self.lock_generated(Asset.objects.get(code="hme_filter", variant_label=""))
        self.assertNotIn("需重新出图", Asset.objects.get(code="hme_filter", variant_label="").tags)

        photos = Path(tempfile.mkdtemp(prefix="mf-ref-"))
        try:
            (photos / "麻醉面罩1.jpg").write_bytes(png_bytes((10, 60, 200)))
            (photos / "ICU 1.jpg").write_bytes(png_bytes((90, 90, 90)))
            (photos / "不认识的东西.jpg").write_bytes(png_bytes((1, 1, 1)))
            call_command("import_reference_photos", str(photos), batch="测试批次", stdout=io.StringIO())
            mask_photo = LibraryImage.objects.get(title="测试批次/麻醉面罩1.jpg")
            icu = LibraryImage.objects.get(title="测试批次/ICU 1.jpg")
            self.assertEqual((mask_photo.kind, mask_photo.privacy_status), ("reference_photo", "clean"))
            self.assertEqual(icu.privacy_status, "needs_review")
            self.assertTrue(Asset.objects.get(code="face_mask", variant_label="").references.filter(pk=mask_photo.pk).exists())
            self.assertFalse(icu.assets.exists() if hasattr(icu, "assets") else Asset.objects.filter(references=icu).exists())
            self.assertTrue(LibraryImage.objects.filter(title="测试批次/不认识的东西.jpg").exists())
        finally:
            shutil.rmtree(photos, ignore_errors=True)

    def test_import_asset_anchors_from_inbox(self):
        from django.core.management import call_command

        inbox = Path(tempfile.mkdtemp(prefix="mf-inbox-"))
        try:
            (inbox / "hemostat.png").write_bytes(png_bytes((250, 250, 250)))
            cut = Image.new("RGBA", (40, 60), (0, 0, 0, 0))
            cut.paste((30, 90, 160, 255), (10, 10, 30, 55))
            buf = io.BytesIO()
            cut.save(buf, "PNG")
            (inbox / "patient@or_intubated.png").write_bytes(buf.getvalue())
            (inbox / "patient@or_intubated.txt").write_text("来源：q07 画面；提示词：……", encoding="utf-8")
            (inbox / "no_such_asset.png").write_bytes(png_bytes())
            out = io.StringIO()
            call_command("import_asset_anchors", str(inbox), case="demo-case", move=True, stdout=out)
            self.assertIn("已导入并定稿 2 个，找不到资产 1 个", out.getvalue())
            hemo = Asset.objects.get(code="hemostat", variant_label="")
            self.assertEqual((hemo.status, hemo.version), ("locked", 1))
            pat = Asset.objects.get(code="patient", variant_label="or_intubated", case=self.case)
            self.assertEqual(pat.status, "locked")
            alpha = Image.open(pat.anchor_transparent.path).getchannel("A")
            self.assertEqual(alpha.getpixel((0, 0)), 0)  # delivered transparency is kept, not re-keyed
            self.assertIn("q07", pat.references.get().notes)
            self.assertTrue((inbox / "_imported" / "hemostat.png").exists())
        finally:
            shutil.rmtree(inbox, ignore_errors=True)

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


REPO = Path(__file__).resolve().parents[3]


@override_settings(MEDIA_ROOT=TMP_MEDIA, TASK_RUNNER="sync", GENERATION_MAX_RETRIES=1, API_TOKEN="")
class CaseCardTests(TestCase):
    def setUp(self):
        from studio.services.cardimport import import_case_card, load_card

        seed_defaults()
        self.card = load_card(REPO / "cases" / "lmx-liver" / "case-card.json")
        self.case, self.stats = import_case_card(self.card)

    def shot(self, number):
        return self.case.shots.get(question_number=number)

    def test_card_import_builds_all_shots_patient_states_and_family(self):
        self.assertEqual(self.case.shots.count(), 24)
        self.assertEqual(self.stats["shots_not_in_card"], [])
        states = set(Asset.objects.filter(case=self.case, code="patient").exclude(variant_label="").values_list("variant_label", flat=True))
        self.assertEqual(states, {"ward_awake", "or_awake", "or_monitored", "or_induction", "or_intubated", "or_draped", "icu_intubated"})
        self.assertTrue(Asset.objects.filter(case=self.case, code="family_wife", variant_label="standing").exists())
        self.assertIn("cell_saver", self.case.kit)
        q5 = self.shot(5)
        self.assertEqual(q5.spec["camera"], "or_wide_door")  # own camera
        self.assertEqual(q5.spec["location"], "or_standard")  # inherited from node
        self.assertIn("三方核查", q5.target_dir)
        self.assertTrue(q5.reference_prompt.startswith("从手术室门口"))

    def test_casting_resolves_roles_to_actor_poses_and_can_be_changed(self):
        q1 = self.shot(1)
        rows = {r["cast_role"]: r for r in q1.reference_plan if r["role"] == "character"}
        self.assertEqual((rows["anesthesiologist"]["code"], rows["anesthesiologist"]["variant"]), ("actor_zhang_wei", "seated"))
        self.assertTrue(rows["anesthesiologist"]["exact_variant"])
        self.assertEqual(rows["family"]["code"], "family_wife")
        # swap the anesthesiologist and drop the family member
        api = APIClient()
        casting = {**self.case.casting, "anesthesiologist": "actor_zhao_min"}
        casting.pop("family")
        r = api.patch(f"/api/cases/{self.case.id}/", {"casting": casting}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        q1.refresh_from_db()
        rows = {r["cast_role"]: r for r in q1.reference_plan if r["role"] == "character"}
        self.assertEqual(rows["anesthesiologist"]["code"], "actor_zhao_min")
        self.assertEqual(rows["family"]["status"], "uncast")

    def test_mock_actor_sprite_is_transparent_and_collage_uses_it(self):
        from studio.services.compose import compose_shot

        room = Asset.objects.get(code="or_standard", variant_label="", scope="global")
        batch = runner.start_asset_generation(room, n=1)
        locking.lock_asset_candidate(batch.candidates.get())
        for code, variant in [("or_standard", "in_surgery"), ("actor_wang_jian", ""), ("actor_wang_jian", "operating")]:
            a = Asset.objects.get(code=code, variant_label=variant, scope="global")
            locking.lock_asset_candidate(runner.start_asset_generation(a, n=1).candidates.get())
        sprite = Image.open(Asset.objects.get(code="actor_wang_jian", variant_label="operating").anchor_transparent.path)
        self.assertEqual(sprite.mode, "RGBA")
        self.assertEqual(sprite.getpixel((3, 3))[3], 0)
        shot = plan_shot(self.shot(11))
        shot = compose_shot(shot, relayout=True)
        self.assertEqual([e["ref"] for e in shot.layout if e["kind"] == "asset"], ["role:surgeon_main"])
        self.assertEqual(Image.open(shot.draft_image.path).size, (1672, 941))
        batch = runner.start_cg_generation(shot, n=1)
        batch.refresh_from_db()
        self.assertEqual(batch.status, "done")
        self.assertEqual((batch.references[0]["role"], batch.references[0]["kind"]), ("base", "draft"))
        self.assertIn("拼版草图", batch.prompt)
        self.assertIn("主刀医生（王建", batch.prompt)

    def test_invalid_card_is_rejected(self):
        from studio.services.cardimport import import_case_card

        bad = {**self.card, "schema": "x"}
        with self.assertRaises(ValidationError):
            import_case_card(bad)
        dup = json.loads(json.dumps(self.card))
        dup["nodes"][1]["target_dir"] = dup["nodes"][0]["target_dir"]
        with self.assertRaises(ValidationError):
            import_case_card(dup)

    def test_demo_builds_every_draft_with_temp_anchors(self):
        from studio.services.demo import TEMP_TAG, build_demo

        result = build_demo(REPO / "cases" / "lmx-liver" / "case-card.json", None, with_cg=False, log=lambda *_: None)
        self.assertEqual(result["drafts"], 24)
        self.assertEqual(result["uncast_roles"], [])
        self.assertFalse(NodeShot.objects.filter(case__code="lmx-liver", draft_image="").exists())
        # over_limit = locked and placed in the collage, just beyond the provider's identity-reference limit
        not_ready = [r for s in NodeShot.objects.filter(case__code="lmx-liver") for r in s.reference_plan if r["status"] not in ("ready", "over_limit")]
        self.assertEqual(not_ready, [])
        self.assertTrue(any(TEMP_TAG in a.tags for a in Asset.objects.filter(code="actor_zhang_wei")))
