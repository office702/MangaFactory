# manga-factory 设计方案 v2：面向 healthcaregame 的临床教学画面生成后端

> 在 `readme.md`（v1）的「资产圣经：人物立绘 / 道具 / 场景 / CG」骨架上，按 healthcaregame（麻醉科教学模拟游戏）的真实需求扩展。
> 基于 2026-11-30 对 `E:\Project\healthcaregame` 的阅读：`cases/lmx-liver/case.json`、`server/case_parser.py`、`server/publish_case.py`、`anesthesia-game/assets/scenes/lmx-liver/**/提示词.md`、`问题图/`。
>
> 修订记录：
> - 2026-11-30 初稿以「镜头」为中心，弱化了立绘和道具。
> - 同日按反馈改回以**可复用资产**为中心：医生、医疗器械、手术室场景跨病例复用；按**题目类型**组织复用和生成模板；每个节点按固定的**生成步骤**出图。

---

## 1. 游戏现状（我们要对接的东西）

### 1.1 内容结构

```
题目类型（手术类型，如「开腹肝胆手术」）          ← 本方案新增的复用层
 └ 题目 / 病例 Case（如 lmx-liver：右半肝切除，56 岁男性）
    └ 阶段 Phase：术前 / 术中 / 术后
       └ 节点 Node（lmx-liver 共 8 个）：病例浏览与床旁访视 … 术后随访与复盘
          └ 考题 Question（共 16 道）：q01 麻醉前访视 … q16 术后复盘
```

- 医院填 Excel《案例信息填写表》，`case_parser.py` 解析成 `case.json`。每个节点有 `scene`（场景与状态信息）和 `scene_key`（ward / preparation / entry / induction / surgery / bloodloss / shock / icu），每道题有 `context`（时间点、生命体征、出血量）。
- `publish_case.py` 为每个节点和每道题生成画面目录，并写一份 `提示词.md` 模板。

### 1.2 画面的消费方式（决定导出格式）

- 目录：`anesthesia-game/assets/scenes/<病例>/<阶段>/<节点>/<qNN-题名>/`
- 一道题优先用自己目录里的图，多张时随机选一张；没有图就用上一级节点目录。所以**一个画面可以定稿多张**。
- 规格：16:9，约 1672×941。左上角约 30%×40% 叠加心电监护，右侧约 1/3 被答题栏遮挡。部分节点水平镜像。
- 已有透明叠加层：`assets/hands/<gesture>-left|right.webp`（第一视角双手）。说明**分层素材在游戏里本来就有用**。

### 1.3 现在怎么出图（人工流程）

- 每张图 = `通用提示词.md` + 本目录 `提示词.md`，手动上传 `surgery.png`（房间、导管）和 `entry.png`（患者面容）作参考。
- 迭代：截图 → 红框标注 → 微信发回 → 重画。
- 这正是「锁定资产 + 参考图合成」的手工版本。本项目要把它系统化。

### 1.4 实际失败模式（来自 `问题图/`）

| 类别 | 典型问题 | 对应的解决手段 |
|---|---|---|
| 气道 | 气管导管从门牙正中伸出、胶布贴法不对 | 道具「经口气管导管（已固定）」定稿图作参考，加核对清单 |
| 术野 | 「开腹中」却只有盖好的铺巾，看不到切口 | 道具或场景「开腹术野 · 右上腹」定稿图作参考 |
| 器械 | 钳子拿反 | 道具「止血钳」标准图，注明握持方向 |
| 人体 | 多余的手、手腕错位、头身分离、病人身体消失 | 人物立绘锚定加减少同屏人数，再框选局部重画 |

**结论**：失败几乎都出在「模型临场发挥」的部分。把医生、器械、术野、手术室做成**定稿资产**，CG 只负责组合，是最直接的解法。v1 的资产圣经思路是对的，需要补上的是**医疗领域的资产分类、复用层级和审核闭环**。

---

## 2. 定位

> 以**资产圣经**为核心：医生、护士、患者（人物立绘）、医疗器械和临床细节（道具）、病房、手术室、ICU（场景）先定稿，并按「全局 / 题目类型 / 病例」三层复用。游戏的每个节点和每道题按固定的**生成步骤**出 CG：解析描述 → 选择或补齐资产 → 选风格 → 多参考合成 → 审核和局部修改 → 导出到游戏目录。

---

## 3. 资产圣经

### 3.1 资产类型（沿用 v1，补充医疗分类）

| `asset_type` | 医疗场景下的内容 | `transparent` 默认 | 差分（`parent_asset_id`） |
|---|---|---|---|
| `character` 人物立绘 | 麻醉医生、外科医生（主刀、助手）、器械护士、巡回护士、家属、**患者** | true | 医生：表情和动作（推药、持喉镜、记录、紧张）；患者：**临床状态**（病号服清醒、入室平卧、已插管、ICU 带管） |
| `item` 道具 | 医疗器械和耗材：麻醉机、监护仪、可视喉镜、气管导管、HME 过滤器、注射器、止血钳、纱布、血袋、自体血回输机… | true | 状态：未使用 / 使用中 / 已固定（如气管导管「已固定于右口角」） |
| `scene` 场景 | 病房、手术室（空、铺巾后、手术中）、ICU、麻醉科办公室、走廊 | false | 同一房间的状态和机位：空房间 → 准备完毕 → 手术中；全景 / 床头视角 / 第一视角 |
| `cg` 剧情画面 | 每个节点和每道题的最终画面（16:9 整图） | false | 同一镜头多张定稿（游戏随机） |

另设 `category` 细分，供检索和生成步骤使用：
- 人物：`anesthesiologist` / `surgeon` / `scrub_nurse` / `circulating_nurse` / `patient` / `family`
- 道具：`airway` / `monitoring` / `infusion` / `surgical_instrument` / `blood_product` / `**surgical_field**`（术野和伤口作为特殊道具：如「右上腹开腹切口 + 拉钩」「肝创面渗血」）
- 场景：`ward` / `or` / `icu` / `office`

### 3.2 三层复用

| 层级 | 放什么 | 例子 |
|---|---|---|
| **全局通用**（所有题目） | 通用医护人物、通用设备、通用场景 | 麻醉医生（男、女各一）、器械护士、麻醉机、监护仪、输液架、注射器、普通病房、标准手术室、ICU 床位 |
| **题目类型**（同类手术共享） | 该类手术特有的器械、术野、体位、手术室布置 | 开腹肝胆手术：右上腹切口术野、肝拉钩、超声刀、自体血回输机；腹腔镜手术：腔镜塔、Trocar、气腹机 |
| **题目 / 病例**（单个病例） | 本病例患者、病例专属物品、所有 CG | 56 岁消瘦男性患者（各临床状态差分）、本例的血袋数量、各节点 CG |

- 下层可以**引用**上层资产，也可以**覆盖**（例如某病例要求主刀是女医生，就在病例层覆盖 `surgeon`）。
- 解析顺序：病例 → 题目类型 → 全局，找到第一个**已定稿**的。
- 新病例开工时，全局和题目类型层通常已经齐全，只需生成患者和 CG。资产越积越多，单个病例的成本越来越低。

### 3.3 资产字段（在 v1 `GameAsset` 基础上）

- `code`：唯一语义标识，如 `anes_doctor_male`、`ett_oral_secured`、`or_standard`、`field_open_ruq`
- `scope`：`global` / `topic_type` / `case`，以及 `topic_type_id`、`case_id`
- `asset_type`、`category`、`tags`
- `locked_appearance`：锁定外貌和材质描述
- `correctness_notes`：**临床正确要点**，如「导管位于右口角，牙垫，白色胶布横贴双颊，接白色弯接头和浅青色 HME 过滤器」。拼进提示词，也自动生成核对清单
- `source`：`ai_generated` / `real_photo` / `licensed_stock` / `manual_upload`（人工精修图可直接作为锚点）
- `usage`：`shippable`（可进游戏，如透明立绘、器械叠加层）或 `reference_only`（只当生图参考，如真实照片）
- `privacy_status`：`clean` / `deidentified` / `needs_review`（见 §8）
- `reference_image`：定稿锚点（锁定后所有用到它的生成都必须带上）
- `transparent`、`status`：沿用 v1，`draft → generating → candidate → locked`
- `version`：重新定稿时加 1，引用它的 CG 标为「待更新」

### 3.4 其他实体

- `TopicType`：题目类型。名称、包含的手术，以及**生成步骤模板**（见 §4.2）和默认风格预设。
- `Case`：从 `case.json` 导入，挂在某个 `TopicType` 下，保留原始 JSON。
- `StylePreset`：阶段风格预设，项目级可编辑。`preop_ward`、`intraop_or`、`intraop_crisis`（紧张但**不加红色滤镜**，报警由游戏 UI 负责）、`postop_icu`、`office_discussion`。
- `LayoutProfile`：游戏版面约束（左上角留空、右侧 1/3 安静、是否镜像、1672×941）。
- `NodeShot`：一个游戏画面目录（节点默认画面或某道题画面），`target_dir` 与 `publish_case.py` 的 `imageDirs` 一致。挂着本画面的**生成步骤实例**。
- `GenerationBatch` / `AssetCandidate`：沿用 v1，额外记录使用的参考资产及版本。
- `ReviewAnnotation`：候选图上的框选标注（区域、问题类型、说明），可一键局部重画。

---

## 4. 每个节点的生成步骤

### 4.1 标准步骤（每个 NodeShot 都按这个顺序走）

| 步骤 | 做什么 | 由谁做 | 产出 |
|---|---|---|---|
| ① 解析描述 | 读节点描述（上游节点分析后端或 `case.json`）：阶段、地点、患者状态、受伤或手术部位、在场人员和动作、用到的器械、情绪 | LLM（结构化输出）+ 人工可改 | `shot_spec` JSON |
| ② 资产匹配 | 按 `shot_spec` 在三层资产里查找场景、人物（含状态差分）、道具和术野 | 规则（按 `code` / `category` / `tags`） | 资产清单：✅ 已定稿 / ⚠️ 缺失 |
| ③ 补齐缺失资产 | 缺的资产先生成：人物立绘（灰底 → 抠图）、道具标准图（白底 → 抠图）、场景空景，审核定稿后**回到资产库**供以后复用 | 生图 + 人工定稿 | 新的锁定资产 |
| ④ 选风格和机位 | 按阶段和节点选风格预设；确定机位（全景 / 床头 / 麻醉医生第一视角 / 特写）和版面约束 | LLM 建议 + 题目类型模板默认 + 人工可改 | 风格、机位、版面 |
| ⑤ 合成 CG | 拼提示词（风格 + 场景 + 人物指代 + 道具指代 + 动作 + 正确要点 + 版面 + 禁止项），按指代顺序带上全部参考图，一次出 N 张 | PromptBuilder（确定性）+ 生图 | 候选图 |
| ⑥ 审核修改 | 逐项勾核对清单；框选问题区域 → 局部重画；或整张重抽 | 医生或开发者 | 合格候选 |
| ⑦ 定稿导出 | 定稿（可多张）→ 裁切缩放到 1672×941 → webp → 按需镜像 → 写入游戏目录，回写 `提示词.md` | 后处理 + 导出 | 游戏可用图片 |

`shot_spec` 示例（第二次低血压 · q11 诊断与处理）：

```json
{
  "phase": "术中", "location": "or_standard", "scene_state": "in_surgery",
  "style_preset": "intraop_crisis",
  "camera": {"view": "wide_from_head", "height": "slightly_high"},
  "characters": [
    {"code": "patient", "state": "or_intubated", "visible": ["face", "ett"]},
    {"code": "surgeon_main", "action": "用纱布压迫肝创面止血"},
    {"code": "surgeon_assist", "action": "持吸引器"},
    {"code": "anes_doctor_male", "visible": "hands_only", "action": "调整输液管路"}
  ],
  "items": ["ett_oral_secured", "hme_filter", "field_open_ruq_oozing", "gauze_bloody_pile", "suction"],
  "must_show": ["右上腹开放术野与渗血创面"],
  "must_not": ["可读的监护数字", "红色滤镜", "多余的手"],
  "variants": 2
}
```

### 4.2 按题目类型定制步骤模板

不同手术类型的画面需求差别很大，所以**步骤模板挂在题目类型上**，节点按自己的 `scene_key` 套用：

```
题目类型：开腹肝胆手术
  ward         → 场景 ward_standard；人物 patient@ward_awake + anes_doctor；风格 preop_ward；机位 床旁中景
  preparation  → 场景 or_standard@empty；道具 麻醉机、监护仪、喉镜、导管托盘；无人物
  entry        → 场景 or_standard@ready；人物 patient@or_awake + 三方人员；道具 监护导联、血压袖带
  induction    → 场景 or_standard@ready；人物 patient@or_supine + anes_doctor（第一视角手）；道具 注射器、可视喉镜、ETT
  surgery      → 场景 or_standard@in_surgery；人物 patient@or_intubated + 外科两人 + 器械护士；道具 field_open_ruq、ETT 已固定
  bloodloss / shock → 同 surgery，风格换 intraop_crisis；道具加 血袋、纱布堆、自体血回输机
  icu          → 场景 icu_bed；人物 patient@icu_intubated；道具 输液泵、引流管
```

- 模板给出默认值，① 解析描述后的 `shot_spec` 在模板之上覆盖。
- 新增题目类型（如腹腔镜胆囊切除）时，复制一份模板改器械和术野即可。全局资产（医生、手术室、麻醉机）不用重做。

---

## 5. 生图引擎与后处理（沿用 v1，补充医疗要求）

- `ImageProviderAdapter`
  - `generate_images(prompt, reference_images, aspect_ratio, n)`：参考图**按角色标注**传入（「参考图 1：患者面容与状态」「参考图 2：手术室」「参考图 3：气管导管固定方式」…）
  - `edit_image(base_image, edit_prompt, reference_images, n, mask=None)`：人物差分、场景变体，以及**框选区域的局部重画**
  - 能力要求：多参考图（≥4 张）、指令或 mask 编辑、16:9。首个适配器对接你们现在出图的模型，另加 Mock
- `PostProcessor`
  - 人物和道具：生成时追加纯灰或纯白无缝背景约束，再在 Celery 里用 rembg / BiRefNet 抠成透明 PNG，原图和透明图都保留
  - CG：裁切缩放到 1672×941，转 webp，按需镜像
- 单张失败独立重试，不影响整批。限流和超时按 provider 配置。

---

## 6. API（沿用 v1，增加题目类型、节点和审核）

| 方法 | 路径 | 说明 |
|---|---|---|
| CRUD | `/api/topic-types/` | 题目类型及其步骤模板、默认风格 |
| CRUD | `/api/assets/` | 资产圣经。可按 `scope` / `asset_type` / `category` / `tags` 过滤，支持上传人工图作锚点 |
| POST | `/api/assets/{id}/lock/` | 指定候选为定稿锚点（版本加 1，下游 CG 标为待更新） |
| POST | `/api/cases/import/` | 导入 `case.json`（或上游分析后端推送同结构 JSON），指定题目类型，生成 NodeShot 骨架 |
| POST | `/api/node-shots/{id}/plan/` | 执行步骤 ①②④：解析描述、匹配资产、选风格。返回资产清单（含缺失项） |
| PATCH | `/api/node-shots/{id}/` | 人工修改 `shot_spec` |
| POST | `/api/generations/` | 统一生成入口：资产（步骤 ③）或 CG（步骤 ⑤），返回 task_id |
| GET | `/api/generations/{task_id}/events/` | SSE 进度，也可轮询 |
| POST | `/api/candidates/{id}/annotations/` | 框选标注 |
| POST | `/api/candidates/{id}/edit/` | 局部重画或差分编辑 |
| POST | `/api/node-shots/{id}/lock/` | CG 定稿（可多张） |
| POST | `/api/cases/{id}/export/` | 导出到游戏目录并回写 `提示词.md`；也可导出 manifest.json 或 zip |

鉴权：开发期工具，用 `.env` 中的静态 token。

---

## 7. 从上游 ai_story 复用什么

新建干净的 Django 5.x + DRF + Celery 项目，只移植少量基础设施：

| 复用 / 参考 | 来源 |
|---|---|
| 生图执行器模式、结果解析、Mock 客户端 | `core/ai_client/executors/*`、`image_result_utils.py`、`mock_*` |
| Redis Pub/Sub 进度推送 + SSE | `core/redis/publisher.py`、`subscriber.py`，`projects/sse_views.py` 的写法 |
| 文件存储、图片下载 | `core/utils/file_storage.py`、`image_downloader.py` |
| 不要 | 剧本、分镜、视频、剪映、agent、mcp、workflows、用户体系、Vue 2 前端 |

上游是 CC BY-NC-SA 4.0，移植的代码受其约束（见 §9 问题 4）。

---

## 8. 隐私与合规

- healthcaregame 仓库里有**真实病历照片和转录**（`现实场景实拍图`、`病例参考资料/*.docx`），含真实姓名、住院号、医院名和医护姓名。
- 规则：
  1. `privacy_status` 不是 `clean` 或 `deidentified` 的资产，**后端禁止作为参考图发送给任何云端生图 API**。
  2. 镜头解析只使用**已脱敏的 `case.json` 字段**，不读取原始 docx 和 xlsx。
  3. 含患者面部的真实照片只用于器械和临床细节参考，先裁掉面部再入库。
  4. 真人医生照片作为人物参考需要肖像授权。
  5. API Key 只走 `.env`，日志不记录参考图内容。

---

## 9. 待确认问题

1. **现有的图是用哪个模型生成的？** 首个适配器对接它。
2. **素材来源**：医生和器械的锚点用 AI 生成后审核、医院实拍，还是图库？
3. ~~题目类型怎么划分~~ **已确认（2026-11-30）**：题目类型 = 手术类型（如开腹肝胆手术、腹腔镜手术、介入手术）。lmx-liver 归入「开腹肝胆手术」。
4. **项目性质和许可证**：healthcaregame 是否会商用或交付医院？如果会，就不移植 CC BY-NC-SA 代码。
5. **审核界面**：嵌入你们的游戏编辑器（只用 API），还是 manga-factory 自带一个简易审核页（资产库浏览、框选、核对清单、定稿）？
6. **分层渲染**：游戏以后是否要像视觉小说那样把透明人物叠在场景上（这样同一背景可复用、表情可替换）？还是始终用合成好的整图 CG，透明立绘只作参考锚点和手部叠加？
