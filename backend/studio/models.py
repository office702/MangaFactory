"""Domain model.

Asset bible (Asset) holds reusable characters / items / scenes in three scopes:
global -> topic type (surgery type) -> case. CGs are produced per NodeShot (one game
image folder: a node's default picture or a question's picture) by combining locked assets.
Every generation is a GenerationBatch of Candidates; candidates can be annotated, edited
region-by-region and locked.
"""
from __future__ import annotations

from django.db import models


class Phase(models.TextChoices):
    PREOP = "术前", "术前"
    INTRAOP = "术中", "术中"
    POSTOP = "术后", "术后"


class TopicType(models.Model):
    """Surgery type (题目类型), e.g. 开腹肝胆手术. Carries the per-scene step template."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    # {scene_key: {style_preset, location, scene_state, camera, characters[], items[], must_show[], must_not[]}}
    step_template = models.JSONField(default=dict, blank=True)
    # Standard instrument / equipment set (器械包) for this surgery type: list of item asset codes.
    kit = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name


class StylePreset(models.Model):
    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=100)
    phase = models.CharField(max_length=8, choices=Phase.choices, blank=True)
    prompt_zh = models.TextField(blank=True)
    prompt_en = models.TextField(blank=True)
    # Positive-phrased "do not" rules; providers without negative prompts get them inline.
    negative_rules = models.JSONField(default=list, blank=True)
    camera_defaults = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return self.name


class LayoutProfile(models.Model):
    """Game layout constraints for full-frame CGs."""

    code = models.SlugField(max_length=64, unique=True)
    name = models.CharField(max_length=100)
    width = models.PositiveIntegerField(default=1672)
    height = models.PositiveIntegerField(default=941)
    aspect_ratio = models.CharField(max_length=10, default="16:9")
    left_top_clear_w = models.FloatField(default=0.30)
    left_top_clear_h = models.FloatField(default=0.40)
    right_quiet = models.FloatField(default=0.33)
    output_format = models.CharField(max_length=8, default="webp")
    notes = models.TextField(blank=True)
    is_default = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class Case(models.Model):
    """One game case (题目/病例), imported from the game's published case.js / case.json."""

    code = models.SlugField(max_length=64, unique=True)  # same as the game's case id, e.g. lmx-liver
    title = models.CharField(max_length=200)
    surgery = models.CharField(max_length=300, blank=True)
    topic_type = models.ForeignKey(TopicType, null=True, blank=True, on_delete=models.SET_NULL, related_name="cases")
    layout = models.ForeignKey(LayoutProfile, null=True, blank=True, on_delete=models.SET_NULL)
    notice = models.JSONField(default=list, blank=True)
    patient_summary = models.TextField(blank=True)
    # 选角: {role: character asset code}, e.g. {"anesthesiologist": "actor_zhang_wei", "patient": "patient"}
    casting = models.JSONField(default=dict, blank=True)
    # Instruments used by this case: topic kit + additions - removals (list of item codes).
    kit = models.JSONField(default=list, blank=True)
    card = models.JSONField(default=dict, blank=True)  # the imported case card, verbatim
    reference_prompt = models.TextField(blank=True)  # the game's 通用提示词 (for comparison)
    raw = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.code} · {self.surgery or self.title}"


class LibraryImage(models.Model):
    """素材库: any image kept for reference or reuse (existing game pictures, photos, overlays...)."""

    class Kind(models.TextChoices):
        EXAMPLE_CG = "example_cg", "范例画面"
        REFERENCE_PHOTO = "reference_photo", "参考照片"
        OVERLAY = "overlay", "叠加层"
        PROBLEM_EXAMPLE = "problem_example", "问题示例"
        OTHER = "other", "其他"

    class Source(models.TextChoices):
        AI_GENERATED = "ai_generated", "AI 生成"
        REAL_PHOTO = "real_photo", "实拍"
        LICENSED_STOCK = "licensed_stock", "图库授权"
        MANUAL_UPLOAD = "manual_upload", "人工上传"

    class Usage(models.TextChoices):
        SHIPPABLE = "shippable", "可进游戏"
        REFERENCE_ONLY = "reference_only", "仅作参考"

    class Privacy(models.TextChoices):
        CLEAN = "clean", "无隐私"
        DEIDENTIFIED = "deidentified", "已脱敏"
        NEEDS_REVIEW = "needs_review", "待审核"

    title = models.CharField(max_length=200)
    image = models.ImageField(upload_to="library/%Y%m")
    thumbnail = models.ImageField(upload_to="library/thumbs/%Y%m", blank=True)
    sha256 = models.CharField(max_length=64, unique=True)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    kind = models.CharField(max_length=20, choices=Kind.choices, default=Kind.OTHER)
    source = models.CharField(max_length=20, choices=Source.choices, default=Source.MANUAL_UPLOAD)
    usage = models.CharField(max_length=20, choices=Usage.choices, default=Usage.REFERENCE_ONLY)
    privacy_status = models.CharField(max_length=20, choices=Privacy.choices, default=Privacy.NEEDS_REVIEW)
    tags = models.JSONField(default=list, blank=True)
    case = models.ForeignKey(Case, null=True, blank=True, on_delete=models.SET_NULL, related_name="library_images")
    phase = models.CharField(max_length=8, blank=True)
    node_name = models.CharField(max_length=100, blank=True)
    question_number = models.PositiveIntegerField(null=True, blank=True)
    target_dir = models.CharField(max_length=300, blank=True, db_index=True)  # game folder it came from
    # The game sometimes reuses the very same picture in other folders (deduplicated by sha256 here).
    also_dirs = models.JSONField(default=list, blank=True)
    source_path = models.CharField(max_length=500, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["target_dir", "title"]

    def __str__(self):
        return self.title

    @property
    def sendable(self) -> bool:
        """May this image be sent to an external generation API?"""
        return self.privacy_status in (self.Privacy.CLEAN, self.Privacy.DEIDENTIFIED)


class Asset(models.Model):
    """资产圣经 entry: character / item / scene (CGs live on NodeShot)."""

    class Type(models.TextChoices):
        CHARACTER = "character", "人物立绘"
        ITEM = "item", "道具"
        SCENE = "scene", "场景"

    class Scope(models.TextChoices):
        GLOBAL = "global", "全局通用"
        TOPIC = "topic_type", "题目类型"
        CASE = "case", "病例"

    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        GENERATING = "generating", "生成中"
        CANDIDATE = "candidate", "候选待选"
        LOCKED = "locked", "已定稿"

    code = models.SlugField(max_length=80)
    name = models.CharField(max_length=100)
    asset_type = models.CharField(max_length=12, choices=Type.choices)
    category = models.CharField(max_length=40, blank=True)
    scope = models.CharField(max_length=12, choices=Scope.choices, default=Scope.GLOBAL)
    topic_type = models.ForeignKey(TopicType, null=True, blank=True, on_delete=models.CASCADE, related_name="assets")
    case = models.ForeignKey(Case, null=True, blank=True, on_delete=models.CASCADE, related_name="assets")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.CASCADE, related_name="variants")
    variant_label = models.SlugField(max_length=60, blank=True)  # e.g. or_intubated / in_surgery / secured
    locked_appearance = models.TextField(blank=True)
    variant_instruction = models.TextField(blank=True)  # for variants: what differs from the parent
    correctness_notes = models.TextField(blank=True)  # clinical must-be-right points, one per line
    tags = models.JSONField(default=list, blank=True)
    source = models.CharField(max_length=20, choices=LibraryImage.Source.choices, default=LibraryImage.Source.AI_GENERATED)
    usage = models.CharField(max_length=20, choices=LibraryImage.Usage.choices, default=LibraryImage.Usage.SHIPPABLE)
    privacy_status = models.CharField(max_length=20, choices=LibraryImage.Privacy.choices, default=LibraryImage.Privacy.CLEAN)
    transparent = models.BooleanField(default=False)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    version = models.PositiveIntegerField(default=0)
    anchor_image = models.ImageField(upload_to="anchors/%Y%m", blank=True)
    anchor_transparent = models.ImageField(upload_to="anchors/%Y%m", blank=True)
    locked_candidate = models.ForeignKey("Candidate", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    references = models.ManyToManyField(LibraryImage, blank=True, related_name="assets")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["scope", "asset_type", "code", "variant_label"]
        constraints = [
            models.UniqueConstraint(
                fields=["code", "variant_label", "scope", "topic_type", "case"], name="uniq_asset_code_variant_scope"
            )
        ]

    def __str__(self):
        label = f"{self.code}@{self.variant_label}" if self.variant_label else self.code
        return f"{label} ({self.get_scope_display()})"

    @property
    def base(self) -> "Asset":
        return self.parent or self

    def default_transparent(self) -> bool:
        return self.asset_type in (self.Type.CHARACTER, self.Type.ITEM)


class NodeShot(models.Model):
    """One game image folder: a node's default picture or one question's picture."""

    class Mode(models.TextChoices):
        COLLAGE = "collage", "拼版重绘"
        MULTI_REF = "multi_ref", "多参考图直出"

    class Status(models.TextChoices):
        NEW = "new", "未规划"
        PLANNED = "planned", "已规划"
        GENERATING = "generating", "生成中"
        REVIEWING = "reviewing", "待审核"
        LOCKED = "locked", "已定稿"

    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="shots")
    phase = models.CharField(max_length=8, choices=Phase.choices)
    node_key = models.CharField(max_length=40)  # case.json node id (n1..) or stage id
    node_name = models.CharField(max_length=100)
    node_order = models.PositiveIntegerField(default=0)
    scene_key = models.CharField(max_length=40, blank=True)  # ward / preparation / entry / induction / ...
    question_number = models.PositiveIntegerField(null=True, blank=True)
    question_text = models.TextField(blank=True)
    description = models.TextField(blank=True)  # node scene + question context (input to planning)
    target_dir = models.CharField(max_length=300)  # relative to the case folder, e.g. 2-术中/4-第一次低血压/q08-发现低血压
    mirror = models.BooleanField(default=False)
    spec = models.JSONField(default=dict, blank=True)
    reference_plan = models.JSONField(default=list, blank=True)
    checklist = models.JSONField(default=list, blank=True)
    prompt = models.TextField(blank=True)
    reference_prompt = models.TextField(blank=True)  # the game's 提示词.md for this folder (for comparison)
    mode = models.CharField(max_length=12, choices=Mode.choices, default=Mode.COLLAGE)
    # Collage placements: [{ref, asset_id, x, y, h, z, flip}] — x = centre, y = feet/bottom line, h = height (fractions)
    layout = models.JSONField(default=list, blank=True)
    draft_image = models.ImageField(upload_to="drafts/%Y%m", blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.NEW)
    stale = models.BooleanField(default=False)  # a referenced asset was re-locked after this shot was locked
    extra_references = models.ManyToManyField(LibraryImage, blank=True, related_name="shots")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["case", "node_order", "question_number"]
        constraints = [models.UniqueConstraint(fields=["case", "target_dir"], name="uniq_shot_dir")]

    def __str__(self):
        q = f" · q{self.question_number:02d}" if self.question_number else ""
        return f"{self.case.code} · {self.node_name}{q}"

    @property
    def game_dir(self) -> str:
        return f"assets/scenes/{self.case.code}/{self.target_dir}"


class GenerationBatch(models.Model):
    class Kind(models.TextChoices):
        ASSET = "asset", "资产生成"
        VARIANT = "variant", "资产差分"
        CG = "cg", "CG 合成"
        EDIT = "edit", "局部修改"
        EXTRACT = "extract", "从画面提取"
        UPLOAD = "upload", "外部上传"

    class Status(models.TextChoices):
        QUEUED = "queued", "排队中"
        RUNNING = "running", "生成中"
        DONE = "done", "完成"
        PARTIAL = "partial", "部分失败"
        FAILED = "failed", "失败"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    asset = models.ForeignKey(Asset, null=True, blank=True, on_delete=models.CASCADE, related_name="batches")
    shot = models.ForeignKey(NodeShot, null=True, blank=True, on_delete=models.CASCADE, related_name="batches")
    base_candidate = models.ForeignKey("Candidate", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    provider = models.CharField(max_length=40)
    prompt = models.TextField()
    negative_prompt = models.TextField(blank=True)
    # [{role, label, kind: asset|library|candidate, id, version, path}]
    references = models.JSONField(default=list, blank=True)
    params = models.JSONField(default=dict, blank=True)  # aspect_ratio, width, height, mask/regions...
    n = models.PositiveSmallIntegerField(default=2)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    progress = models.PositiveSmallIntegerField(default=0)  # finished images (ok or failed)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class Candidate(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "等待"
        OK = "ok", "成功"
        FAILED = "failed", "失败"

    batch = models.ForeignKey(GenerationBatch, on_delete=models.CASCADE, related_name="candidates")
    asset = models.ForeignKey(Asset, null=True, blank=True, on_delete=models.CASCADE, related_name="candidates")
    shot = models.ForeignKey(NodeShot, null=True, blank=True, on_delete=models.CASCADE, related_name="candidates")
    index = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    image = models.ImageField(upload_to="candidates/%Y%m", blank=True)
    transparent_image = models.ImageField(upload_to="candidates/%Y%m", blank=True)
    thumbnail = models.ImageField(upload_to="candidates/thumbs/%Y%m", blank=True)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.TextField(blank=True)
    locked = models.BooleanField(default=False)
    rejected = models.BooleanField(default=False)
    checklist_result = models.JSONField(default=dict, blank=True)  # {item_index: true/false}
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "index"]


class ReviewAnnotation(models.Model):
    class Issue(models.TextChoices):
        ANATOMY = "anatomy", "人体结构"
        AIRWAY = "airway", "气道/插管"
        WOUND = "wound", "伤口/术野"
        INSTRUMENT = "instrument", "器械"
        TEXT = "text", "文字/数字"
        LAYOUT = "layout", "版面"
        IDENTITY = "identity", "人物一致性"
        OTHER = "other", "其他"

    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="annotations")
    # Box in fractions of the image size (0..1), independent of resolution.
    x = models.FloatField()
    y = models.FloatField()
    w = models.FloatField()
    h = models.FloatField()
    issue_type = models.CharField(max_length=12, choices=Issue.choices, default=Issue.OTHER)
    note = models.TextField(blank=True)
    resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class VideoClip(models.Model):
    """A short video made from a shot's finished picture (first frame) and a motion prompt."""

    class Status(models.TextChoices):
        QUEUED = "queued", "排队中"
        RUNNING = "running", "生成中"
        DONE = "done", "完成"
        FAILED = "failed", "失败"

    shot = models.ForeignKey(NodeShot, null=True, blank=True, on_delete=models.CASCADE, related_name="videos")
    source_candidate = models.ForeignKey(Candidate, null=True, blank=True, on_delete=models.SET_NULL, related_name="videos")
    provider = models.CharField(max_length=40)
    model = models.CharField(max_length=60)
    prompt = models.TextField(blank=True)
    params = models.JSONField(default=dict, blank=True)  # duration, resolution, ratio, audio
    task_id = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED)
    video = models.FileField(upload_to="videos/%Y%m", blank=True)
    duration = models.FloatField(default=0)
    usage = models.JSONField(default=dict, blank=True)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
