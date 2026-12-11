from __future__ import annotations

import json
import time
from pathlib import Path

from django.conf import settings
from django.db.models import Q
from django.http import HttpResponseForbidden, StreamingHttpResponse
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from .auth import request_has_token
from .models import (
    Asset, Candidate, Case, GenerationBatch, LayoutProfile, LibraryImage, NodeShot, ReviewAnnotation, StylePreset,
    TopicType, VideoClip,
)
from .providers import get_provider, list_providers
from .providers.video import RATIOS, RESOLUTIONS, QwenVideoProvider, video_available
from .serializers import (
    AssetSerializer, CandidateSerializer, CaseSerializer, GenerationBatchSerializer, LayoutProfileSerializer,
    LibraryImageSerializer, NodeShotSerializer, ReviewAnnotationSerializer, StylePresetSerializer, TopicTypeSerializer,
    VideoClipSerializer,
)
from .services import locking, prompt_builder, runner, video
from .services.exporter import export_case
from .services.images import make_thumbnail, open_image, safe_stem, save_image_field, sha256_bytes, suffix_of
from .services.cardimport import import_case_card
from .services.compose import CAMERA_PRESETS, compose_shot
from .services.importer import import_case, import_game_images
from . import seed_data
from .services.planner import plan_shot
from .services.resolver import visible_assets


def _int(v, default=None):
    try:
        return int(v)
    except (TypeError, ValueError):
        return default


def _max_refs(provider_name=None) -> int:
    try:
        return get_provider(provider_name).capabilities.max_references
    except KeyError as exc:
        raise ValidationError(str(exc.args[0]))


class TopicTypeViewSet(viewsets.ModelViewSet):
    queryset = TopicType.objects.all().order_by("name")
    serializer_class = TopicTypeSerializer


class StylePresetViewSet(viewsets.ModelViewSet):
    queryset = StylePreset.objects.all().order_by("phase", "code")
    serializer_class = StylePresetSerializer


class LayoutProfileViewSet(viewsets.ModelViewSet):
    queryset = LayoutProfile.objects.all()
    serializer_class = LayoutProfileSerializer


class LibraryImageViewSet(viewsets.ModelViewSet):
    serializer_class = LibraryImageSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        qs = LibraryImage.objects.select_related("case")
        p = self.request.query_params
        for key in ("kind", "source", "usage", "privacy_status", "phase", "target_dir"):
            if p.get(key):
                qs = qs.filter(**{key: p[key]})
        if p.get("case"):
            qs = qs.filter(case__code=p["case"]) if not p["case"].isdigit() else qs.filter(case_id=p["case"])
        if p.get("q"):
            qs = qs.filter(Q(title__icontains=p["q"]) | Q(notes__icontains=p["q"]) | Q(node_name__icontains=p["q"]))
        if p.get("tag"):
            # JSON is stored ASCII-escaped in SQLite, so match tags in Python (library sizes are small).
            ids = [i.id for i in qs.only("id", "tags") if p["tag"] in (i.tags or [])]
            qs = qs.filter(id__in=ids)
        return qs

    def create(self, request, *args, **kwargs):
        upload = request.FILES.get("image")
        if not upload:
            raise ValidationError({"image": "请上传图片文件"})
        data = upload.read()
        digest = sha256_bytes(data)
        existing = LibraryImage.objects.filter(sha256=digest).first()
        if existing:
            return Response(LibraryImageSerializer(existing).data, status=status.HTTP_200_OK)
        try:
            img = open_image(data)
        except Exception:
            raise ValidationError({"image": "无法识别的图片"})
        meta = {k: request.data.get(k) for k in ("title", "kind", "source", "usage", "privacy_status", "notes", "phase", "node_name") if request.data.get(k)}
        tags = request.data.get("tags")
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.replace("，", ",").split(",") if t.strip()]
        lib = LibraryImage(
            sha256=digest, width=img.width, height=img.height, title=meta.pop("title", upload.name),
            tags=tags or [], source_path=f"upload:{upload.name}", **meta,
        )
        if lib.source == LibraryImage.Source.REAL_PHOTO and "privacy_status" not in meta:
            lib.privacy_status = LibraryImage.Privacy.NEEDS_REVIEW
        stem = safe_stem(Path(upload.name).stem)
        save_image_field(lib.image, data, f"{stem}{suffix_of(upload.name)}")
        save_image_field(lib.thumbnail, make_thumbnail(data), f"{stem}.webp")
        lib.full_clean(exclude=["image", "thumbnail", "sha256"])
        lib.save()
        return Response(LibraryImageSerializer(lib).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def facets(self, request):
        qs = LibraryImage.objects.all()
        return Response({
            "kinds": LibraryImage.Kind.choices,
            "sources": LibraryImage.Source.choices,
            "usages": LibraryImage.Usage.choices,
            "privacy": LibraryImage.Privacy.choices,
            "target_dirs": sorted(set(qs.exclude(target_dir="").values_list("target_dir", flat=True))),
            "total": qs.count(),
        })


class AssetViewSet(viewsets.ModelViewSet):
    serializer_class = AssetSerializer
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get_queryset(self):
        qs = Asset.objects.select_related("parent", "topic_type", "case")
        p = self.request.query_params
        for key in ("scope", "asset_type", "status", "category", "code"):
            if p.get(key):
                qs = qs.filter(**{key: p[key]})
        if p.get("parent"):
            qs = qs.filter(parent_id=p["parent"])
        if p.get("base_only") == "1":
            qs = qs.filter(parent__isnull=True)
        if p.get("topic_type"):
            qs = qs.filter(topic_type_id=p["topic_type"])
        if p.get("q"):
            qs = qs.filter(Q(name__icontains=p["q"]) | Q(code__icontains=p["q"]) | Q(locked_appearance__icontains=p["q"]))
        if p.get("for_case"):
            case = Case.objects.filter(pk=p["for_case"]).first()
            ids = [a.id for a in visible_assets(case)]
            qs = qs.filter(id__in=ids)
        elif p.get("case"):
            qs = qs.filter(case_id=p["case"])
        return qs

    def perform_create(self, serializer):
        asset = serializer.save()
        if "transparent" not in self.request.data:
            asset.transparent = asset.default_transparent()
            asset.save(update_fields=["transparent"])

    @action(detail=True, methods=["get"])
    def candidates(self, request, pk=None):
        asset = self.get_object()
        return Response(CandidateSerializer(asset.candidates.select_related("batch"), many=True).data)

    @action(detail=True, methods=["get"], url_path="prompt-preview")
    def prompt_preview(self, request, pk=None):
        asset = self.get_object()
        if asset.parent_id:
            if not asset.parent.anchor_image:
                return Response({"prompt": "", "references": [], "note": f"需先定稿主资产「{asset.parent.name}」"})
            built = prompt_builder.build_variant_prompt(asset)
        else:
            built = prompt_builder.build_asset_prompt(asset)
        return Response({"prompt": built.prompt, "negative": built.negative, "params": built.params, "references": built.references})

    @action(detail=True, methods=["post"])
    def generate(self, request, pk=None):
        asset = self.get_object()
        batch = runner.start_asset_generation(
            asset, n=_int(request.data.get("n"), 2), provider=request.data.get("provider") or None,
            prompt_override=request.data.get("prompt") or "",
        )
        return Response(GenerationBatchSerializer(batch).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def extract(self, request, pk=None):
        """From an existing generated picture: ask the model to lift the boxed person / item out as this asset."""
        asset = self.get_object()
        lib = LibraryImage.objects.filter(pk=request.data.get("library_image_id")).first()
        if lib is None:
            raise ValidationError({"library_image_id": "素材不存在"})
        batch = runner.start_extraction(
            asset, lib, box=request.data.get("box"), note=request.data.get("note") or "",
            n=_int(request.data.get("n"), 2), provider=request.data.get("provider") or None,
            prompt_override=request.data.get("prompt") or "",
        )
        return Response(GenerationBatchSerializer(batch).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"], url_path="extract-preview")
    def extract_preview(self, request, pk=None):
        asset = self.get_object()
        lib = LibraryImage.objects.filter(pk=request.data.get("library_image_id")).first()
        if lib is None:
            raise ValidationError({"library_image_id": "素材不存在"})
        built = prompt_builder.build_extract_prompt(asset, lib, runner._clean_box(request.data.get("box")), request.data.get("note") or "")
        return Response({"prompt": built.prompt})

    @action(detail=True, methods=["post"], url_path="lock-from-library")
    def lock_from_library(self, request, pk=None):
        asset = self.get_object()
        lib = LibraryImage.objects.filter(pk=request.data.get("library_image_id")).first()
        if lib is None:
            raise ValidationError({"library_image_id": "素材不存在"})
        return Response(AssetSerializer(locking.lock_asset_from_library(asset, lib)).data)

    @action(detail=True, methods=["post"], url_path="upload-anchor")
    def upload_anchor(self, request, pk=None):
        """Manually retouched picture -> library (manual_upload) -> locked anchor."""
        asset = self.get_object()
        upload = request.FILES.get("image")
        if not upload:
            raise ValidationError({"image": "请上传图片文件"})
        data = upload.read()
        digest = sha256_bytes(data)
        lib = LibraryImage.objects.filter(sha256=digest).first()
        if lib is None:
            img = open_image(data)
            lib = LibraryImage(sha256=digest, width=img.width, height=img.height, title=f"{asset.name} 人工定稿图",
                               kind=LibraryImage.Kind.OTHER, source=LibraryImage.Source.MANUAL_UPLOAD,
                               usage=LibraryImage.Usage.SHIPPABLE, privacy_status=request.data.get("privacy_status") or LibraryImage.Privacy.CLEAN,
                               source_path=f"upload:{upload.name}")
            save_image_field(lib.image, data, f"{safe_stem(asset.code)}{suffix_of(upload.name)}")
            save_image_field(lib.thumbnail, make_thumbnail(data), f"{safe_stem(asset.code)}.webp")
            lib.save()
        return Response(AssetSerializer(locking.lock_asset_from_library(asset, lib)).data)

    @action(detail=True, methods=["post"], url_path="create-variant")
    def create_variant(self, request, pk=None):
        base = self.get_object().base
        label = (request.data.get("variant_label") or "").strip()
        if not label:
            raise ValidationError({"variant_label": "请填写差分标签"})
        data = {
            "code": base.code, "name": request.data.get("name") or f"{base.name} · {label}", "asset_type": base.asset_type,
            "category": base.category, "scope": base.scope, "topic_type": base.topic_type_id, "case": base.case_id,
            "parent": base.id, "variant_label": label, "variant_instruction": request.data.get("variant_instruction", ""),
            "correctness_notes": request.data.get("correctness_notes", ""), "transparent": base.transparent,
        }
        ser = AssetSerializer(data=data)
        ser.is_valid(raise_exception=True)
        return Response(AssetSerializer(ser.save()).data, status=status.HTTP_201_CREATED)


class CaseViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    queryset = Case.objects.select_related("topic_type").order_by("code")
    serializer_class = CaseSerializer

    @action(detail=False, methods=["post"], url_path="import")
    def import_from_game(self, request):
        code = (request.data.get("case_code") or "").strip()
        if not code:
            raise ValidationError({"case_code": "请填写游戏病例 id，例如 lmx-liver"})
        game = Path(request.data.get("game_dir") or settings.HEALTHCAREGAME_DIR)
        if not (game / "anesthesia-game" / "cases" / code / "case.js").exists():
            raise ValidationError({"case_code": f"未找到 {game}/anesthesia-game/cases/{code}/case.js"})
        topic = TopicType.objects.filter(pk=request.data.get("topic_type")).first() if request.data.get("topic_type") else None
        case, stats = import_case(game, code, topic)
        for shot in case.shots.filter(spec={}):
            plan_shot(shot, max_refs=_max_refs())
        if request.data.get("images", True) not in (False, "false", "0"):
            stats["library"] = import_game_images(game, code)
        return Response({"case": CaseSerializer(case).data, "stats": stats})

    def perform_update(self, serializer):
        before = dict(serializer.instance.casting or {})
        case = serializer.save()
        if (case.casting or {}) != before:
            for shot in case.shots.all():
                plan_shot(shot, max_refs=_max_refs())
                if shot.draft_image:
                    compose_shot(shot, relayout=True)

    @action(detail=True, methods=["get"])
    def card(self, request, pk=None):
        return Response(self.get_object().card or {})

    @action(detail=False, methods=["post"], url_path="import-card")
    def import_card(self, request):
        card = request.data.get("card") if isinstance(request.data, dict) and "card" in request.data else request.data
        upload = request.FILES.get("file") if hasattr(request, "FILES") else None
        if upload:
            card = json.loads(upload.read().decode("utf-8"))
        if not isinstance(card, dict):
            raise ValidationError({"card": "请提供病例卡 JSON"})
        case, stats = import_case_card(card)
        if request.query_params.get("game_images") == "1":
            stats["library"] = import_game_images(Path(settings.HEALTHCAREGAME_DIR), case.code)
        return Response({"case": CaseSerializer(case).data, "stats": stats})

    @action(detail=False, methods=["post"], url_path="plan-intake")
    def plan_intake(self, request):
        """Surgery record + questions -> case card (DeepSeek picks scene templates); optionally import it."""
        from .services.intake import build_card

        data = request.data if isinstance(request.data, dict) else {}
        intake = data.get("intake", data)
        if not isinstance(intake, dict):
            raise ValidationError({"intake": "请提供病历 JSON"})
        card, report = build_card(intake, use_llm=data.get("use_llm", True) not in (False, "0", "false"))
        out = {"card": card, "report": report}
        if data.get("import") in (True, "1", "true"):
            case, stats = import_case_card(card)
            out.update(case=CaseSerializer(case).data, stats=stats)
        return Response(out)

    @action(detail=True, methods=["post"], url_path="add-shot")
    def add_shot(self, request, pk=None):
        """Hand-made shot: new node / question / extra scene; its spec comes from the template, a copy or the body."""
        from .services.shots import create_shot

        case = self.get_object()
        d = request.data
        copy_from = None
        if d.get("copy_from"):
            copy_from = NodeShot.objects.filter(pk=d["copy_from"]).first()
            if copy_from is None:
                raise ValidationError({"copy_from": "要复制的画面不存在"})
        shot = create_shot(
            case, kind=d.get("kind") or "question", phase=d.get("phase") or "", node_order=d.get("node_order"),
            node_name=d.get("node_name") or "", scene_key=d.get("scene_key") or "",
            question_number=d.get("question_number"), question_text=d.get("question_text") or "",
            description=d.get("description") or "", folder=d.get("folder") or "", copy_from=copy_from,
            spec=d.get("spec") if isinstance(d.get("spec"), dict) else None,
        )
        if d.get("compose", True):
            shot = compose_shot(shot, relayout=True)
        return Response(NodeShotSerializer(shot).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="update-node")
    def update_node(self, request, pk=None):
        """Rename a node / change its phase or scene type (optionally renaming the game folder too)."""
        from .services import shots as shot_ops

        case = self.get_object()
        d = request.data
        order = shot_ops.update_node(
            case, _int(d.get("node_order")), node_name=d.get("node_name"), phase=d.get("phase") or None,
            scene_key=d.get("scene_key"), rename_folder=str(d.get("rename_folder", "")).lower() in ("1", "true", "yes", "on"),
        )
        return Response({"node_order": order, "node_dir": shot_ops.node_dir_of(case, order)})

    @action(detail=True, methods=["post"], url_path="move-node")
    def move_node(self, request, pk=None):
        from .services import shots as shot_ops

        case = self.get_object()
        direction = -1 if str(request.data.get("direction")) in ("-1", "up") else 1
        return Response({"node_order": shot_ops.move_node(case, _int(request.data.get("node_order")), direction)})

    @action(detail=True, methods=["post"], url_path="delete-node")
    def delete_node(self, request, pk=None):
        from .services import shots as shot_ops

        case = self.get_object()
        return Response({"deleted": shot_ops.delete_node(case, _int(request.data.get("node_order")))})

    @action(detail=True, methods=["post"], url_path="use-game-examples")
    def use_game_examples(self, request, pk=None):
        """Every shot: its existing healthcaregame pictures -> candidates (skips ones already added)."""
        from .services.uploads import add_library_candidates, game_examples

        case = self.get_object()
        lock = str(request.data.get("lock", "")).lower() in ("1", "true", "yes", "on")
        added = shots = 0
        for shot in case.shots.all():
            batch = add_library_candidates(shot, list(game_examples(shot)), lock=lock)
            if batch is not None:
                added += batch.n
                shots += 1
        return Response({"added": added, "shots": shots})

    @action(detail=True, methods=["post"], url_path="compose-all")
    def compose_all(self, request, pk=None):
        case = self.get_object()
        n = 0
        for shot in case.shots.all():
            plan_shot(shot, max_refs=_max_refs())
            compose_shot(shot, relayout=bool(request.data.get("relayout", True)))
            n += 1
        return Response({"composed": n})

    @action(detail=True, methods=["post"], url_path="plan-all")
    def plan_all(self, request, pk=None):
        case = self.get_object()
        reset = bool(request.data.get("reset"))
        n = 0
        for shot in case.shots.all():
            plan_shot(shot, reset=reset, max_refs=_max_refs())
            n += 1
        return Response({"planned": n})

    @action(detail=True, methods=["post"])
    def export(self, request, pk=None):
        case = self.get_object()
        root = request.data.get("root") or None
        return Response(export_case(case, Path(root) if root else None))

    @action(detail=True, methods=["get"], url_path="asset-needs")
    def asset_needs(self, request, pk=None):
        """Which assets this case's shots need, and whether each is ready (步骤 ② summary)."""
        case = self.get_object()
        needs: dict = {}
        for shot in case.shots.all():
            for row in shot.reference_plan:
                key = (row["code"], row["variant"])
                entry = needs.setdefault(key, {**{k: row[k] for k in ("code", "variant", "role", "asset_id", "asset_name", "asset_scope", "status", "exact_variant")}, "shots": 0})
                entry["shots"] += 1
        order = {"missing": 0, "unlocked": 1, "over_limit": 2, "ready": 3}
        return Response(sorted(needs.values(), key=lambda e: (order.get(e["status"], 9), e["role"], e["code"])))


class NodeShotViewSet(viewsets.ModelViewSet):
    serializer_class = NodeShotSerializer
    http_method_names = ["get", "patch", "post", "delete", "head", "options"]

    def get_queryset(self):
        qs = NodeShot.objects.select_related("case")
        p = self.request.query_params
        if p.get("case"):
            qs = qs.filter(case_id=p["case"]) if p["case"].isdigit() else qs.filter(case__code=p["case"])
        for key in ("phase", "status", "scene_key"):
            if p.get(key):
                qs = qs.filter(**{key: p[key]})
        return qs

    def create(self, request, *args, **kwargs):
        raise ValidationError("画面由病例导入生成")

    def perform_destroy(self, instance):
        from .services.shots import delete_shot_files

        delete_shot_files(instance)

    @action(detail=True, methods=["post"])
    def relocate(self, request, pk=None):
        """Move a question / extra scene into another node and/or rename its folder."""
        from .services.shots import relocate_shot

        d = request.data
        shot = relocate_shot(self.get_object(), node_order=_int(d.get("node_order")) if d.get("node_order") not in (None, "") else None,
                             folder=d.get("folder") or None)
        return Response(NodeShotSerializer(shot).data)

    def perform_update(self, serializer):
        shot = serializer.save()
        if "spec" in self.request.data:
            plan_shot(shot, reset=False, max_refs=_max_refs())
            if shot.draft_image:
                compose_shot(shot, relayout=True)
        elif "layout" in self.request.data:
            compose_shot(shot, relayout=False)

    @action(detail=True, methods=["post"])
    def compose(self, request, pk=None):
        shot = plan_shot(self.get_object(), max_refs=_max_refs())
        shot = compose_shot(shot, relayout=bool(request.data.get("relayout")))
        return Response(NodeShotSerializer(shot).data)

    @action(detail=True, methods=["post"])
    def plan(self, request, pk=None):
        shot = plan_shot(self.get_object(), reset=bool(request.data.get("reset")), max_refs=_max_refs(request.data.get("provider")))
        return Response(NodeShotSerializer(shot).data)

    @action(detail=True, methods=["get"], url_path="prompt-preview")
    def prompt_preview(self, request, pk=None):
        shot = self.get_object()
        if not shot.spec:
            return Response({"prompt": "", "references": [], "note": "尚未规划"})
        built = prompt_builder.build_cg_prompt(shot)
        return Response({"prompt": built.prompt, "negative": built.negative, "params": built.params, "references": built.references})

    @action(detail=True, methods=["post"])
    def generate(self, request, pk=None):
        shot = self.get_object()
        batch = runner.start_cg_generation(
            shot, n=_int(request.data.get("n")), provider=request.data.get("provider") or None,
            prompt_override=request.data.get("prompt") or "", mode=request.data.get("mode") or None,
        )
        return Response(GenerationBatchSerializer(batch).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["get"])
    def candidates(self, request, pk=None):
        shot = self.get_object()
        return Response(CandidateSerializer(shot.candidates.select_related("batch").prefetch_related("annotations"), many=True).data)

    @action(detail=True, methods=["get", "post"])
    def videos(self, request, pk=None):
        """GET: this shot's video clips. POST: make one from a finished picture (default: the newest locked one)."""
        shot = self.get_object()
        if request.method == "POST":
            d = request.data
            clip = video.start_clip(
                shot, candidate_id=d.get("candidate_id") or None, prompt=d.get("prompt", ""), model=d.get("model", ""),
                duration=d.get("duration", 5), resolution=d.get("resolution", "720P"), ratio=d.get("ratio", "adaptive"),
                audio=bool(d.get("audio", False)),
            )
            clip.refresh_from_db()
            return Response(VideoClipSerializer(clip).data, status=status.HTTP_201_CREATED)
        clips = shot.videos.select_related("source_candidate")
        return Response(VideoClipSerializer(clips, many=True).data)

    @action(detail=True, methods=["post"])
    def upload(self, request, pk=None):
        """Finished pictures made elsewhere -> candidates of this shot (form field `images`, several allowed)."""
        from .services.uploads import add_shot_uploads

        shot = self.get_object()
        files = request.FILES.getlist("images") or request.FILES.getlist("image")
        lock = str(request.data.get("lock", "")).lower() in ("1", "true", "yes", "on")
        batch = add_shot_uploads(shot, [(f.name, f.read()) for f in files], lock=lock, note=request.data.get("note") or "")
        return Response(GenerationBatchSerializer(batch).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def examples(self, request, pk=None):
        """Existing game pictures for this folder (imported into the library)."""
        from .services.uploads import game_examples, used_library_ids

        shot = self.get_object()
        used = used_library_ids(shot)
        data = LibraryImageSerializer(game_examples(shot), many=True).data
        for row in data:
            row["used_as_candidate"] = row["id"] in used
        return Response(data)

    @action(detail=True, methods=["post"], url_path="use-example")
    def use_example(self, request, pk=None):
        """A game picture already in the library -> candidate of this shot (so it can be reviewed / finalized)."""
        from .services.uploads import add_library_candidates

        shot = self.get_object()
        ids = request.data.get("library_image_ids") or [request.data.get("library_image_id")]
        libs = list(LibraryImage.objects.filter(id__in=[i for i in ids if i]))
        if not libs:
            raise ValidationError({"library_image_id": "素材不存在"})
        lock = str(request.data.get("lock", "")).lower() in ("1", "true", "yes", "on")
        batch = add_library_candidates(shot, libs, lock=lock)
        if batch is None:
            return Response({"detail": "这些图已经是候选图了"}, status=status.HTTP_200_OK)
        return Response(GenerationBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


class CandidateViewSet(mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = Candidate.objects.select_related("batch", "asset", "shot")
    serializer_class = CandidateSerializer

    @action(detail=True, methods=["post"])
    def lock(self, request, pk=None):
        cand = self.get_object()
        if cand.asset_id and not cand.shot_id:
            return Response({"asset": AssetSerializer(locking.lock_asset_candidate(cand)).data})
        locked = request.data.get("locked", True) not in (False, "false", "0")
        shot = locking.set_shot_candidate_locked(cand, locked)
        return Response({"shot": NodeShotSerializer(shot).data})

    @action(detail=True, methods=["get", "post"])
    def annotations(self, request, pk=None):
        cand = self.get_object()
        if request.method == "GET":
            return Response(ReviewAnnotationSerializer(cand.annotations.all(), many=True).data)
        ser = ReviewAnnotationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save(candidate=cand)
        return Response(ser.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def edit(self, request, pk=None):
        cand = self.get_object()
        batch = runner.start_region_edit(
            cand, annotation_ids=request.data.get("annotation_ids") or None,
            instruction=request.data.get("instruction") or "", n=_int(request.data.get("n"), 1),
            provider=request.data.get("provider") or None,
        )
        return Response(GenerationBatchSerializer(batch).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def revise(self, request, pk=None):
        """Reviewer's comment -> DeepSeek turns it into a precise fix (local edit or redraw) -> new candidates."""
        from .services.revise import revise

        refined, batch = revise(
            self.get_object(), request.data.get("comment") or "", n=_int(request.data.get("n"), 1),
            provider=request.data.get("provider") or None, mode=request.data.get("mode") or "",
        )
        return Response({"refined": refined, "batch": GenerationBatchSerializer(batch).data}, status=status.HTTP_202_ACCEPTED)


class ReviewAnnotationViewSet(mixins.UpdateModelMixin, mixins.DestroyModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = ReviewAnnotation.objects.all()
    serializer_class = ReviewAnnotationSerializer


class GenerationBatchViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = GenerationBatchSerializer

    def get_queryset(self):
        qs = GenerationBatch.objects.select_related("asset", "shot", "shot__case")
        p = self.request.query_params
        if p.get("active") == "1":
            qs = qs.filter(status__in=[GenerationBatch.Status.QUEUED, GenerationBatch.Status.RUNNING])
        if p.get("asset"):
            qs = qs.filter(asset_id=p["asset"])
        if p.get("shot"):
            qs = qs.filter(shot_id=p["shot"])
        return qs

    def list(self, request, *args, **kwargs):
        qs = self.get_queryset()[: _int(request.query_params.get("limit"), 50)]
        return Response(self.get_serializer(qs, many=True).data)


@api_view(["GET"])
def meta(request):
    """Vocabulary for the UI: roles, poses, camera presets."""
    return Response({
        "roles": seed_data.ROLE_LABELS,
        "role_categories": seed_data.ROLE_CATEGORIES,
        "poses": {k: v[0] for k, v in seed_data.POSES.items()},
        "cameras": {k: prompt_builder.CAMERA_TEXT.get(k, k) for k in CAMERA_PRESETS},
        "scene_keys": {
            "ward": "病房", "preparation": "麻醉准备（空手术室）", "office": "办公室讨论", "entry": "入室",
            "induction": "麻醉诱导", "surgery": "手术中", "bloodloss": "术中出血", "shock": "休克 / 危急", "icu": "ICU",
        },
    })


@api_view(["GET"])
def providers(request):
    return Response(list_providers())


@api_view(["GET"])
def video_providers(request):
    return Response({
        "available": video_available(),
        "models": QwenVideoProvider.models(),
        "resolutions": list(RESOLUTIONS),
        "ratios": list(RATIOS),
        "default_prompt": video.DEFAULT_MOTION,
    })


class VideoClipViewSet(mixins.RetrieveModelMixin, mixins.DestroyModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = VideoClipSerializer

    def get_queryset(self):
        qs = VideoClip.objects.select_related("source_candidate")
        shot = self.request.query_params.get("shot")
        return qs.filter(shot_id=shot) if shot else qs

    def perform_destroy(self, instance):
        if instance.video:
            instance.video.delete(save=False)
        instance.delete()

    @action(detail=True, methods=["post"])
    def resume(self, request, pk=None):
        clip = self.get_object()
        video.resume_clip(clip)
        clip.refresh_from_db()
        return Response(VideoClipSerializer(clip).data)


@api_view(["GET"])
def overview(request):
    return Response({
        "library": LibraryImage.objects.count(),
        "assets": Asset.objects.count(),
        "assets_locked": Asset.objects.filter(status=Asset.Status.LOCKED).count(),
        "cases": Case.objects.count(),
        "shots": NodeShot.objects.count(),
        "shots_locked": NodeShot.objects.filter(status=NodeShot.Status.LOCKED).count(),
        "shots_stale": NodeShot.objects.filter(stale=True).count(),
        "batches_active": GenerationBatch.objects.filter(status__in=["queued", "running"]).count(),
        "default_provider": settings.DEFAULT_IMAGE_PROVIDER,
        "task_runner": settings.TASK_RUNNER,
        "export_dir": str(settings.EXPORT_SCENES_DIR),
        "token_required": bool(settings.API_TOKEN),
    })


def batch_events(request, pk: int):
    """SSE: batch status + candidates until the batch finishes. Reads the DB, so it needs no Redis."""
    if not request_has_token(request):
        return HttpResponseForbidden("token required")

    def stream():
        last = None
        deadline = time.time() + 15 * 60
        while time.time() < deadline:
            batch = GenerationBatch.objects.filter(pk=pk).first()
            if batch is None:
                yield "event: error\ndata: {\"detail\": \"not found\"}\n\n"
                return
            payload = {
                "batch": GenerationBatchSerializer(batch).data,
                "candidates": CandidateSerializer(batch.candidates.all(), many=True).data,
            }
            body = json.dumps(payload, ensure_ascii=False, default=str)
            if body != last:
                last = body
                yield f"event: progress\ndata: {body}\n\n"
            else:
                yield ": keepalive\n\n"
            if batch.status in (GenerationBatch.Status.DONE, GenerationBatch.Status.PARTIAL, GenerationBatch.Status.FAILED):
                yield f"event: done\ndata: {json.dumps({'status': batch.status})}\n\n"
                return
            time.sleep(0.7)

    resp = StreamingHttpResponse(stream(), content_type="text/event-stream")
    resp["Cache-Control"] = "no-cache"
    resp["X-Accel-Buffering"] = "no"
    return resp
