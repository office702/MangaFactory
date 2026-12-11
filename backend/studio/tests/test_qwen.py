"""Qianwen image / video providers with the HTTP layer faked (no network, no cost)."""
import base64
import io
from unittest import mock

from django.core.files.base import ContentFile
from django.test import TestCase, override_settings
from PIL import Image
from rest_framework.test import APIClient

from studio.models import Candidate, GenerationBatch, NodeShot, VideoClip
from studio.providers import ProviderError, registry
from studio.providers.base import RefImage, Region
from studio.providers.qwen import QwenClient, QwenImageProvider, WanImageProvider, fit_size
from studio.providers.video import QwenVideoProvider
from studio.services import video

from .test_studio import TMP_MEDIA, StudioTestBase, png_bytes

FAKE_KEY = "sk-test"


def ref(i, label="参考", size=(64, 48)):
    return RefImage(index=i, role="base" if i == 0 else "character", label=label, data=png_bytes(size=size))


class FakeResp:
    def __init__(self, status=200, json_data=None, content=b""):
        self.status_code = status
        self._json = json_data
        self.content = content
        self.text = str(json_data)

    def json(self):
        if self._json is None:
            raise ValueError("no json")
        return self._json

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(str(self.status_code))


@override_settings(QWEN_API_KEY=FAKE_KEY)
class QwenImageTests(TestCase):
    def test_fit_size_respects_pixel_and_ratio_limits(self):
        self.assertEqual(fit_size(1672, 941, 512, 2048), (1672, 936))
        w, h = fit_size(4096, 4096, 512, 2048)
        self.assertLessEqual(w * h, 2048 * 2048)
        w, h = fit_size(100, 100, 768, 2048)
        self.assertGreaterEqual(w * h, 768 * 768)
        w, h = fit_size(10000, 100, 512, 2048)
        self.assertLessEqual(w / h, 8.0 + 1e-6)

    @mock.patch("studio.providers.qwen.requests")
    def test_qwen_generate_sends_images_in_order_and_folds_negatives(self, req):
        out_png = png_bytes((10, 200, 10), (32, 32))
        req.post.return_value = FakeResp(json_data={
            "request_id": "r1",
            "output": {"choices": [{"message": {"content": [{"image": "https://x/result.png"}]}}]},
        })
        req.get.return_value = FakeResp(content=out_png)
        req.RequestException = Exception
        p = QwenImageProvider()
        res = p.generate_image("画一间手术室，参考图 1 是张医生", [ref(1, "张医生"), ref(2, "监护仪")],
                               width=1672, height=941, aspect_ratio="16:9", negative_prompt="文字", seed=5)
        self.assertEqual(res.data, out_png)
        body = req.post.call_args.kwargs["json"]
        headers = req.post.call_args.kwargs["headers"]
        self.assertEqual(headers["Authorization"], f"Bearer {FAKE_KEY}")
        self.assertNotIn("X-DashScope-Async", headers)
        content = body["input"]["messages"][0]["content"]
        self.assertEqual(len(content), 3)
        self.assertTrue(content[0]["image"].startswith("data:image/jpeg;base64,"))
        text = content[2]["text"]
        self.assertIn("图1 即参考图 1（张医生）", text)
        self.assertIn("图2 即参考图 2（监护仪）", text)
        self.assertIn("画面避免：文字", text)  # 2.1 has no negative_prompt field
        self.assertNotIn("negative_prompt", body["parameters"])
        self.assertEqual(body["parameters"]["size"], "1672*936")
        self.assertEqual(body["parameters"]["seed"], 5)
        self.assertEqual(body["model"], "qwen-image-2.1-pro")

    @mock.patch("studio.providers.qwen.requests")
    def test_bad_request_is_not_retried(self, req):
        req.post.return_value = FakeResp(400, {"code": "InvalidParameter", "message": "bad size"})
        req.RequestException = Exception
        with self.assertRaises(ProviderError) as ctx:
            QwenImageProvider().generate_image("x", [], width=512, height=512, aspect_ratio="1:1")
        self.assertFalse(ctx.exception.retryable)
        req.post.return_value = FakeResp(429, {"code": "Throttling", "message": "slow down"})
        with self.assertRaises(ProviderError) as ctx:
            QwenImageProvider().generate_image("x", [], width=512, height=512, aspect_ratio="1:1")
        self.assertTrue(ctx.exception.retryable)

    @mock.patch("studio.providers.qwen.time.sleep", lambda *_: None)
    @mock.patch("studio.providers.qwen.requests")
    def test_wan_edit_is_async_and_maps_regions_to_bbox(self, req):
        req.RequestException = Exception
        req.post.return_value = FakeResp(json_data={"output": {"task_id": "t1", "task_status": "PENDING"}})
        out_png = png_bytes((1, 2, 3), (16, 16))
        req.get.side_effect = [
            FakeResp(json_data={"output": {"task_status": "RUNNING"}}),
            FakeResp(json_data={"output": {"task_status": "SUCCEEDED",
                                           "choices": [{"message": {"content": [{"image": "https://x/r.png"}]}}]}}),
            FakeResp(content=out_png),
        ]
        base = ref(0, "原图", size=(1000, 500))
        res = WanImageProvider(poll_interval=0).edit_image(
            base, "修改", [ref(1)], regions=[Region(0.1, 0.2, 0.3, 0.4, "手")], seed=1)
        self.assertEqual(res.data, out_png)
        self.assertEqual(req.post.call_args.kwargs["headers"]["X-DashScope-Async"], "enable")
        params = req.post.call_args.kwargs["json"]["parameters"]
        self.assertEqual(params["bbox_list"], [[[100, 100, 400, 300]], []])
        self.assertEqual(res.meta["task_id"], "t1")

    @mock.patch("studio.providers.qwen.time.sleep", lambda *_: None)
    @mock.patch("studio.providers.qwen.requests")
    def test_failed_task_raises(self, req):
        req.RequestException = Exception
        req.get.return_value = FakeResp(json_data={"output": {"task_status": "FAILED", "code": "DataInspectionFailed", "message": "x"}})
        with self.assertRaises(ProviderError) as ctx:
            QwenClient().wait_task("t", interval=0)
        self.assertFalse(ctx.exception.retryable)

    def test_registry_hides_qwen_without_key(self):
        self.assertIn("qwen-image", [p["name"] for p in registry.list_providers()])
        with override_settings(QWEN_API_KEY=""):
            self.assertNotIn("qwen-image", [p["name"] for p in registry.list_providers()])
            with self.assertRaises(KeyError):
                registry.get_provider("qwen-image")

    def test_data_url_flattens_transparency_and_caps_size(self):
        from studio.providers.qwen import data_url

        img = Image.new("RGBA", (3000, 1000), (0, 0, 0, 0))
        buf = io.BytesIO()
        img.save(buf, "PNG")
        url = data_url(buf.getvalue())
        out = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))
        self.assertEqual(out.mode, "RGB")
        self.assertEqual(max(out.size), 2048)
        self.assertEqual(out.getpixel((10, 10)), (255, 255, 255))


class FakeVideoProvider(QwenVideoProvider):
    def __init__(self, polls):
        super().__init__(client=object())
        self.polls = list(polls)
        self.submitted = []

    def submit(self, model, prompt, first_frame=None, **kw):
        self.submitted.append((model, prompt, len(first_frame or b""), kw))
        return "task-1"

    def poll(self, task_id):
        from studio.providers.video import VideoPoll

        return self.polls.pop(0)

    def download(self, url):
        return b"MP4DATA"


@override_settings(MEDIA_ROOT=TMP_MEDIA, TASK_RUNNER="sync", API_TOKEN="", QWEN_API_KEY=FAKE_KEY)
class VideoClipTests(StudioTestBase):
    def finished_shot(self) -> tuple[NodeShot, Candidate]:
        shot = self.shock_question()
        batch = GenerationBatch.objects.create(kind=GenerationBatch.Kind.UPLOAD, shot=shot, provider="mock", prompt="x", n=1)
        cand = Candidate.objects.create(batch=batch, shot=shot, status=Candidate.Status.OK, locked=True)
        cand.image.save("c.png", ContentFile(png_bytes(size=(320, 180))), save=True)
        return shot, cand

    def test_clip_runs_from_locked_picture_and_stores_mp4(self):
        from studio.providers.video import VideoPoll

        shot, cand = self.finished_shot()
        fake = FakeVideoProvider([VideoPoll("RUNNING"), VideoPoll("SUCCEEDED", "https://x/v.mp4", usage={"output_video_duration": 5})])
        with mock.patch.object(video, "get_video_provider", return_value=fake), mock.patch.object(video, "POLL_INTERVAL", 0):
            clip = video.start_clip(shot, duration=5, resolution="480P")
        clip.refresh_from_db()
        self.assertEqual(clip.status, VideoClip.Status.DONE, clip.error)
        self.assertEqual(clip.source_candidate, cand)
        self.assertEqual(clip.task_id, "task-1")
        self.assertEqual(clip.duration, 5.0)
        with clip.video.open("rb") as f:
            self.assertEqual(f.read(), b"MP4DATA")
        model, prompt, size, kw = fake.submitted[0]
        self.assertEqual(model, "happywan-prime")
        self.assertGreater(size, 0)
        self.assertEqual(kw["resolution"], "480P")

    def test_failed_task_and_resume_does_not_resubmit(self):
        from studio.providers.video import VideoPoll

        shot, _ = self.finished_shot()
        fake = FakeVideoProvider([VideoPoll("FAILED", error="DataInspectionFailed")])
        with mock.patch.object(video, "get_video_provider", return_value=fake), mock.patch.object(video, "POLL_INTERVAL", 0):
            clip = video.start_clip(shot)
        clip.refresh_from_db()
        self.assertEqual(clip.status, VideoClip.Status.FAILED)
        self.assertIn("DataInspectionFailed", clip.error)
        # resume polls the same task id; no second submission
        fake2 = FakeVideoProvider([VideoPoll("SUCCEEDED", "https://x/v.mp4")])
        with mock.patch.object(video, "get_video_provider", return_value=fake2), mock.patch.object(video, "POLL_INTERVAL", 0):
            video.resume_clip(clip)
        clip.refresh_from_db()
        self.assertEqual(clip.status, VideoClip.Status.DONE)
        self.assertEqual(fake2.submitted, [])

    def test_validation(self):
        from rest_framework.exceptions import ValidationError

        shot = self.shock_question()
        with self.assertRaises(ValidationError):
            video.start_clip(shot)  # nothing locked yet
        shot, _ = self.finished_shot()
        with self.assertRaises(ValidationError):
            video.start_clip(shot, duration=99)
        with self.assertRaises(ValidationError):
            video.start_clip(shot, model="nope")
        with override_settings(QWEN_API_KEY=""):
            with self.assertRaises(ValidationError):
                video.start_clip(shot)

    def test_api(self):
        from studio.providers.video import VideoPoll

        shot, _ = self.finished_shot()
        api = APIClient()
        info = api.get("/api/video-providers/").json()
        self.assertTrue(info["available"])
        self.assertIn("happywan-prime", [m["name"] for m in info["models"]])
        fake = FakeVideoProvider([VideoPoll("SUCCEEDED", "https://x/v.mp4")])
        with mock.patch.object(video, "get_video_provider", return_value=fake), mock.patch.object(video, "POLL_INTERVAL", 0):
            r = api.post(f"/api/shots/{shot.id}/videos/", {"duration": 3, "resolution": "480P"}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        self.assertEqual(r.json()["status"], "done")
        self.assertTrue(r.json()["video_url"].endswith(".mp4"))
        listed = api.get(f"/api/shots/{shot.id}/videos/").json()
        self.assertEqual(len(listed), 1)
        r = api.delete(f"/api/videos/{listed[0]['id']}/")
        self.assertEqual(r.status_code, 204)
        bad = api.post(f"/api/shots/{shot.id}/videos/", {"duration": 1}, format="json")
        self.assertEqual(bad.status_code, 400)
