# 项目交接指令：基于 `xhongc/ai_story` 裁剪改造为「写实风文字冒险网页游戏 · 美术资产生成后端」

## 0. 背景与目标定位

- **目标**：将一个完整的多媒体 AI 漫剧平台（`xhongc/ai_story`），裁剪并二开改造为一个**纯图片、写实拟真风格、面向文字冒险网页游戏的离线开发期美术资产生成后端**。
- **使用模式**：仅在**游戏开发阶段（非商业化项目）**&#x4F7F;用。由我们自己的前端编辑器负责解析剧情并提取结构化提示词，调用本后端异步批量出图；开发者在前端预览、筛选、重抽并定稿后，将最终图片资源静态打包进网页游戏。
- **核心痛点**：解决每次重新生成导致的人物换脸、道具走样、画风漂移问题，并支持分层资产（人物/道具透明底 PNG + 场景/CG 整图）。

---

## 1. 技术栈与仓库裁剪原则（必须先盘点再动手）

本项目保留 `xhongc/ai_story` 原有的 **Django + DRF + Celery + Redis + SSE** 后端骨架，彻底移除音视频与冗长自动编剧链路。

### 第一步：代码盘点（执行任何删除前必做）

请先扫描当前仓库的目录结构（重点查看 `backend/apps/`、`backend/core/`、`frontend/` 及 `docker-compose` 配置），列出所有目录与模块职责，输出一&#x4EFD;**《模块保留/删除/新增清单》**&#x5E76;向我确认，不要凭猜测删文件。

### 裁剪与保留边界

- **删除/剥离**：
  - 视频生成（I2V）、运镜规划、TTS 配音、音频/字幕/BGM、FFmpeg 剪辑与成片合成导出相关模块。
  - 原有的“一句话自动写长篇小说/漫剧剧本”的复杂多轮编剧模块。
  - `frontend/` 原漫剧工作台前端可剥离或仅作归档（本后端直接通过 REST API + SSE 对接我们自己的游戏前端编辑器）。
- **保留并改造**：
  - `backend/core/`：保留公共 AI 客户端抽象、API Key/多模型配置管理、异常重试与日志基础设施。
  - `Celery + Redis` 异步任务调度（`tasks.py`）与 `SSE` 进度推送（`sse_views.py`）。
  - `backend/apps/` 下的领域建模规范（`models.py`、`serializers.py`、`views.py`、`processors.py`）。

---

## 2. 核心业务架构与数据模型改造要求

请将后端重构为围绕 **「项目画风锁 + 资产圣经（Asset Bible）+ 批量生图流水线 + 自动抠图后处理」** 运转：

### A. 项目与全局画风锁（`GameProject`）

- 维护游戏项目元信息及全局锁定参数：
  - `style_prefix`：全局写实画风锚定词（如摄影质感、胶片/电影布光、写实皮肤纹理、镜头焦段规范）。
  - `negative_constraints`：写实避坑负向约束（禁止二次元/卡通/蜡像塑料感/多余肢体/乱码文字/水印）。
  - `default_provider` / `model_config`：默认使用的云端生图模型配置。

### B. 资产圣经（`GameAsset`：Character / Item / Scene / CG）

这是保证出图稳定性的核心表，**绝不允许只靠纯文本从零重抽**：

- `asset_type`：枚举 `character`（人物立绘）、`item`（工具/道具）、`scene`（无人场景底图）、`cg`（剧情事件插画）。
- `code`：唯一语义标识符（如 `detective_lin`、`brass_flashlight`、`rainy_alley_night`），供游戏前端在请求时引用。
- `locked_appearance`：锁定外貌/材质描述（如年龄、发型、面部特征、服装材质或金属做旧细节）。
- `parent_asset_id`（可选）：用于人物**表情/姿态差分**或场景**昼夜变体**，关联已定稿的主资产。
- `reference_image_url`：**定稿锚点图**（一旦定稿锁定，后续所有涉及该角色/工具的出图必须带上此图作为参考）。
- `transparent`（布尔值）：
  - `character` 和 `item` 默认 `true`（需要去背景透明底 PNG）；
  - `scene` 和 `cg` 默认 `false`（完整写实整图）。
- `status`：状态机 `draft -> generating -> candidate（候选待选）-> locked（已定稿锁定）`。

### C. 多候选生成与定稿机制（`GenerationBatch` & `AssetCandidate`）

因为是开发期离线预生成：

- 单次生成任务支持指定 `num_candidates`（默认 `1~4` 张），异步生成后全部保留在候选池供前端预览挑选。
- 支持前端调用接口：
  - **挑选定稿（Lock）**：将某张候选图设为该资产（或该表情差分/该幕 CG）的最终定稿图。
  - **单张重抽（Re-roll）**：不满意时保留原参考图和结构化参数重新抽一批。
  - **局部微调/差分编辑（Edit）**：基于某张已定稿图片，传入修改指令生成新变体（例如：保持人物外貌服装完全不变，只将表情改为受伤皱眉）。
  - **资源导出（Export Manifest）**：支持按游戏前端约定格式导出某项目所有已 `locked` 资产的图片文件/相对路径与 `manifest.json` 映射表，方便直接打包进网页游戏。

---

## 3. 生图引擎与后处理流水线设计

### A. 云端多图参考生图抽象层（`ImageProviderAdapter`）

不依赖本地显卡 ComfyUI，默认对接**支持多图参考的云端写实生图 API**，请设计统一抽象接口并实现可切换适配器（优先支持如 **Google Gemini 图像模型 / 火山方舟 Seedream / FLUX Kontext** 等协议）：

1. `generate_images(prompt, reference_images, aspect_ratio, n) -> list[ImageResult]`
   - 当 `reference_images` 非空时，必须将关联资产的 `reference_image_url`（如人物定妆照 + 工具标准图 + 场景底图）按角色标签一起传给模型，确保写实一致性和光影融合。
2. `edit_image(base_image, edit_prompt, reference_images, n) -> list[ImageResult]`
   - 专门用于**人物表情/动作差分**与**场景昼夜/天气变体**，强制保留底图构图与主体身份特征。

### B. 自动抠图后处理（`PostProcessor`）

针对 `transparent=true` 的 `character`（人物立绘）和 `item`（工具/道具）：

1. **生图阶段约束**：Prompt 组装器自动追加“纯中性灰/纯白摄影棚无缝背景、均匀柔光、主体完整不裁切、无复杂投影”的约束，最大化降低抠图边缘瑕疵。
2. **抠图阶段**：生成原图后，在 Celery 异步任务内自动执行去背景处理（保留原图 + 生成带 Alpha 透明通道的 PNG，例如集成轻量化本地抠图库 `rembg` / `BiRefNet` 或可配置云端抠图接口，要求边缘干净、无白边灰边），最终同时返回 `raw_image_url` 和 `transparent_image_url`。

---

## 4. 后端 Prompt 组装器规范（`PromptBuilder`）

**核心规则**：前端传给后端的&#x662F;**“结构化资产 ID + 动作/剧情描述”**，后端必须通过 `PromptBuilder` 自动查库拼接为以下 4 类标准化写实 Prompt，再发给生图 API：

1. **人物标准立绘（`character` 主资产）**：
   - 结构：`[全局写实画风锁] + [人物锁定外貌/年龄/五官/服装细节] + [半身/全身正面或微侧站姿、自然平视镜头、完整主体无裁切] + [纯中性灰无缝摄影棚背景、均匀柔和影棚布光] + [写实避坑负向约束]`
2. **人物表情/姿态差分（`character` 关联 `parent_asset_id`）**：
   - 强制走 `edit_image(base_image=主立绘)`，结构：`Strict identity preservation: keep the exact same person, face structure, hairstyle, clothing, lighting, camera angle, and seamless neutral gray background from the reference image. Only modify the facial expression and subtle pose to: [前端传入的差分动作/表情描述].`
3. **工具/道具标准图（`item`）**：
   - 结构：`[全局写实画风锁] + [道具名称与锁定材质细节（金属磨损/木纹/皮革质感）] + [游戏道具标准展示视角（如微俯视或正侧面特写）、主体居中完整] + [纯白无缝影棚背景、干净接触阴影、微距产品摄影质感] + [写实避坑负向约束]`
4. **场景空景（`scene`）与剧情事件整图（`cg`）**：
   - **`scene`**：`[全局写实画风锁] + [环境、建筑、天气、时代氛围、光源方向] + [无人空景、电影级广角构图、真实景深] + [禁止出现任何人物或文字]`
   - **`cg`（多参考融合）**：后端自动读取前端传入的 `character_codes`、`item_codes` 和 `scene_code` 对应的已锁定 `reference_image_url`，生成带明确指代关系的 Prompt：
     - `Photorealistic cinematic film still. Use [Reference Image 1] for the exact facial identity and outfit of character [名称]; use [Reference Image 2] for the exact design and material of item [道具名]; set the environment based on [Reference Image 3 / 场景描述]. Action and composition: [前端传入的剧情动作与镜头景别]. Maintain consistent realistic lighting, natural shadows, and film grain. [写实避坑负向约束]`

---

## 5. 对接游戏前端的核心 API 契约建议

请围绕以下接口设计 DRF Views + SSE：

1. **资产圣经 CRUD**：
   - `POST /api/projects/`：创建/配置游戏项目及全局写实画风锁。
   - `GET/POST/PATCH /api/assets/`：管理人物、工具、场景基础资产（支持上传人工精修图直接作为参考锚点）。
2. **异步批量生成与重抽**：
   - `POST /api/generations/`：接收前端分析提取后的结构化生成请求：
     ```json
     {
       "project_id": 1,
       "asset_type": "cg",
       "target_code": "ch01_scene03_clue",
       "character_codes": ["detective_lin"],
       "item_codes": ["brass_flashlight"],
       "scene_code": "rainy_alley_night",
       "action_prompt": "林侦探蹲在雨夜巷口地面，右手举起黄铜手电筒照向积水中的脚印，神情凝重",
       "aspect_ratio": "16:9",
       "num_candidates": 2,
       "transparent": false
     }
     ```
   - 返回 `task_id`，前端通过 `GET /api/generations/{task_id}/events/`（SSE）或轮询获取进度与候选图列表。
3. **选图定稿与资源导出**：
   - `POST /api/assets/{asset_id}/lock/`：指定某张 `candidate_id` 为定稿参考图。
   - `GET /api/projects/{project_id}/export-manifest/`：打包或返回所有已定稿资产清单（按 `characters/`、`items/`、`scenes/`、`cgs/` 分类），供前端写入游戏资源目录。

---

## 6. 你的工作方式与交付要求

1. **分阶段执行，严禁一把梭哈**：
   - **Stage 1**：先阅读现有仓库，输出《代码盘点与裁剪方案》《新数据模型设计》《API 接口文档》，等我确认后再改代码；
   - **Stage 2**：执行无用模块裁剪、新建/迁移 Django Models、清理 Celery 任务与依赖；
   - **Stage 3**：实现 `ImageProviderAdapter`（至少完整实现 1 个云端多图参考适配器 + Mock 测试模式）、`PromptBuilder` 和 `PostProcessor`（自动透明抠图）；
   - **Stage 4**：补充核心接口单测与端到端调用示例（curl / Python 测试脚本），确保 `docker-compose` 或本地服务可一键启动运行。
2. **代码规范**：
   - 保持 Django + Celery 异步队列清晰，所有生图 API Key 严格通过环境变量 `.env` 注入。
   - 对生图接口的限流、超时、单张失败重试做好异常隔离（一批出 4 张时，某 1 张失败不应导致整批结果丢失）。
