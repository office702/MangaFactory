from rest_framework import serializers

from .models import (
    Asset, Candidate, Case, GenerationBatch, LayoutProfile, LibraryImage, NodeShot, ReviewAnnotation,
    StylePreset, TopicType, VideoClip,
)


def _url(field):
    try:
        return field.url if field else ""
    except ValueError:
        return ""


class TopicTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = TopicType
        fields = ["id", "code", "name", "description", "step_template", "created_at", "updated_at"]


class StylePresetSerializer(serializers.ModelSerializer):
    class Meta:
        model = StylePreset
        fields = "__all__"


class LayoutProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = LayoutProfile
        fields = "__all__"


class LibraryImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()
    case_code = serializers.CharField(source="case.code", default="", read_only=True)

    class Meta:
        model = LibraryImage
        fields = [
            "id", "title", "image_url", "thumbnail_url", "width", "height", "kind", "source", "usage",
            "privacy_status", "tags", "case", "case_code", "phase", "node_name", "question_number", "target_dir",
            "source_path", "notes", "created_at",
        ]
        read_only_fields = ["width", "height", "source_path", "created_at"]

    def get_image_url(self, o):
        return _url(o.image)

    def get_thumbnail_url(self, o):
        return _url(o.thumbnail) or _url(o.image)


class CandidateSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    transparent_url = serializers.SerializerMethodField()
    thumbnail_url = serializers.SerializerMethodField()
    batch_kind = serializers.CharField(source="batch.kind", read_only=True)
    batch_provider = serializers.CharField(source="batch.provider", read_only=True)
    batch_prompt = serializers.CharField(source="batch.prompt", read_only=True)
    batch_references = serializers.JSONField(source="batch.references", read_only=True)
    base_candidate = serializers.IntegerField(source="batch.base_candidate_id", read_only=True)
    annotations = serializers.SerializerMethodField()

    class Meta:
        model = Candidate
        fields = [
            "id", "batch", "batch_kind", "batch_provider", "batch_prompt", "batch_references", "base_candidate", "asset", "shot",
            "index", "status", "image_url", "transparent_url", "thumbnail_url", "width", "height", "attempts",
            "error", "locked", "rejected", "checklist_result", "annotations", "created_at",
        ]
        read_only_fields = [f for f in fields if f not in ("rejected", "checklist_result")]

    def get_image_url(self, o):
        return _url(o.image)

    def get_transparent_url(self, o):
        return _url(o.transparent_image)

    def get_thumbnail_url(self, o):
        return _url(o.thumbnail) or _url(o.image)

    def get_annotations(self, o):
        return ReviewAnnotationSerializer(o.annotations.all(), many=True).data


class ReviewAnnotationSerializer(serializers.ModelSerializer):
    issue_label = serializers.CharField(source="get_issue_type_display", read_only=True)

    class Meta:
        model = ReviewAnnotation
        fields = ["id", "candidate", "x", "y", "w", "h", "issue_type", "issue_label", "note", "resolved", "created_at"]
        read_only_fields = ["candidate", "created_at"]

    def validate(self, attrs):
        for k in ("x", "y", "w", "h"):
            if k in attrs and not 0 <= attrs[k] <= 1:
                raise serializers.ValidationError({k: "必须在 0..1 之间（相对图片尺寸）"})
        return attrs


class AssetSerializer(serializers.ModelSerializer):
    anchor_url = serializers.SerializerMethodField()
    anchor_transparent_url = serializers.SerializerMethodField()
    scope_label = serializers.CharField(source="get_scope_display", read_only=True)
    type_label = serializers.CharField(source="get_asset_type_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    parent_name = serializers.CharField(source="parent.name", default="", read_only=True)
    parent_status = serializers.CharField(source="parent.status", default="", read_only=True)
    topic_type_name = serializers.CharField(source="topic_type.name", default="", read_only=True)
    case_code = serializers.CharField(source="case.code", default="", read_only=True)
    variant_count = serializers.IntegerField(source="variants.count", read_only=True)
    reference_ids = serializers.PrimaryKeyRelatedField(source="references", many=True, queryset=LibraryImage.objects.all(), required=False)

    class Meta:
        model = Asset
        fields = [
            "id", "code", "name", "asset_type", "type_label", "category", "scope", "scope_label", "topic_type",
            "topic_type_name", "case", "case_code", "parent", "parent_name", "parent_status", "variant_label",
            "variant_count", "locked_appearance", "variant_instruction", "correctness_notes", "tags", "source", "usage",
            "privacy_status", "transparent", "status", "status_label", "version", "anchor_url",
            "anchor_transparent_url", "locked_candidate", "reference_ids", "created_at", "updated_at",
        ]
        read_only_fields = ["status", "version", "locked_candidate", "created_at", "updated_at"]

    def get_anchor_url(self, o):
        return _url(o.anchor_image)

    def get_anchor_transparent_url(self, o):
        return _url(o.anchor_transparent)

    def validate(self, attrs):
        scope = attrs.get("scope", getattr(self.instance, "scope", Asset.Scope.GLOBAL))
        topic = attrs.get("topic_type", getattr(self.instance, "topic_type", None))
        case = attrs.get("case", getattr(self.instance, "case", None))
        if scope == Asset.Scope.TOPIC and topic is None:
            raise serializers.ValidationError({"topic_type": "题目类型资产必须指定题目类型"})
        if scope == Asset.Scope.CASE and case is None:
            raise serializers.ValidationError({"case": "病例资产必须指定病例"})
        if scope == Asset.Scope.GLOBAL:
            attrs["topic_type"], attrs["case"] = None, None
        elif scope == Asset.Scope.TOPIC:
            attrs["case"] = None
        else:
            attrs["topic_type"] = None
        code = attrs.get("code", getattr(self.instance, "code", ""))
        variant = attrs.get("variant_label", getattr(self.instance, "variant_label", ""))
        dup = Asset.objects.filter(code=code, variant_label=variant, scope=scope, topic_type=attrs.get("topic_type"), case=attrs.get("case"))
        if self.instance:
            dup = dup.exclude(pk=self.instance.pk)
        if dup.exists():
            raise serializers.ValidationError({"code": "同一层级下已存在相同 code 和差分标签的资产"})
        parent = attrs.get("parent", getattr(self.instance, "parent", None))
        if parent is not None and not variant:
            raise serializers.ValidationError({"variant_label": "差分资产需要填写差分标签"})
        return attrs


class CaseSerializer(serializers.ModelSerializer):
    topic_type_name = serializers.CharField(source="topic_type.name", default="", read_only=True)
    shot_count = serializers.IntegerField(source="shots.count", read_only=True)
    locked_count = serializers.SerializerMethodField()

    class Meta:
        model = Case
        fields = [
            "id", "code", "title", "surgery", "topic_type", "topic_type_name", "layout", "notice", "patient_summary",
            "casting", "kit", "reference_prompt", "has_card", "shot_count", "locked_count", "created_at", "updated_at",
        ]

    has_card = serializers.SerializerMethodField()

    def get_has_card(self, o):
        return bool(o.card)

    def get_locked_count(self, o):
        return o.shots.filter(status=NodeShot.Status.LOCKED).count()


class NodeShotSerializer(serializers.ModelSerializer):
    case_code = serializers.CharField(source="case.code", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    game_dir = serializers.CharField(read_only=True)
    candidate_count = serializers.SerializerMethodField()
    locked_candidates = serializers.SerializerMethodField()
    extra_reference_ids = serializers.PrimaryKeyRelatedField(source="extra_references", many=True, queryset=LibraryImage.objects.all(), required=False)

    class Meta:
        model = NodeShot
        fields = [
            "id", "case", "case_code", "phase", "node_key", "node_name", "node_order", "scene_key", "question_number",
            "question_text", "description", "target_dir", "game_dir", "mirror", "spec", "reference_plan", "checklist",
            "prompt", "reference_prompt", "mode", "layout", "draft_url", "status", "status_label", "stale", "candidate_count",
            "locked_candidates", "extra_reference_ids", "created_at", "updated_at",
        ]
        read_only_fields = ["case", "target_dir", "reference_plan", "checklist", "prompt", "status", "stale", "created_at", "updated_at"]

    draft_url = serializers.SerializerMethodField()

    def get_draft_url(self, o):
        url = _url(o.draft_image)
        return f"{url}?t={int(o.updated_at.timestamp())}" if url else ""

    def get_candidate_count(self, o):
        return o.candidates.filter(status=Candidate.Status.OK).count()

    def get_locked_candidates(self, o):
        return [
            {"id": c.id, "thumbnail_url": _url(c.thumbnail) or _url(c.image)}
            for c in o.candidates.filter(locked=True)
        ]


class GenerationBatchSerializer(serializers.ModelSerializer):
    kind_label = serializers.CharField(source="get_kind_display", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    target = serializers.SerializerMethodField()

    class Meta:
        model = GenerationBatch
        fields = [
            "id", "kind", "kind_label", "asset", "shot", "base_candidate", "provider", "prompt", "negative_prompt",
            "references", "params", "n", "status", "status_label", "progress", "error", "target", "created_at", "finished_at",
        ]

    def get_target(self, o):
        if o.asset_id:
            return {"type": "asset", "id": o.asset_id, "name": str(o.asset.name)}
        if o.shot_id:
            return {"type": "shot", "id": o.shot_id, "name": str(o.shot)}
        return None


class VideoClipSerializer(serializers.ModelSerializer):
    video_url = serializers.SerializerMethodField()
    poster_url = serializers.SerializerMethodField()
    status_label = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = VideoClip
        fields = [
            "id", "shot", "source_candidate", "provider", "model", "prompt", "params", "task_id", "status",
            "status_label", "video_url", "poster_url", "duration", "usage", "error", "created_at", "finished_at",
        ]
        read_only_fields = fields

    def get_video_url(self, o):
        return _url(o.video)

    def get_poster_url(self, o):
        c = o.source_candidate
        return _url(c.image) if c else ""
