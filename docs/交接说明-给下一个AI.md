# 交接说明（给接手的 AI）

更新：2026-12-02。仓库 `E:\Project\manga-factory`，分支 `master`。**近两轮的改动都还没有提交**（用户没要求提交前不要提交；没有配置远程仓库）。

## 1. 这个项目是什么

「画面工坊」：给麻醉科教学游戏 healthcaregame（`E:\Project\healthcaregame`）批量出场景图的工作台。

- 流程：病例卡 JSON → 导入（每个节点 / 每道考题对应一个「画面」，目录和游戏 `anesthesia-game/assets/scenes/<病例>/...` 一致）→ 资产匹配（人物 + 姿态、患者状态、器械、场景，按「病例 → 手术类型 → 全局」复用）→ 拼版草图 → AI 重绘 → 审核（核对清单 / 框选局部重画）→ 定稿导出。
- 后端：Django 5.2 + DRF，`backend/studio/`，SQLite。
- 前端：`frontend/`，改编自 ai_story 的 Vue 2 前端（**CC BY-NC-SA 4.0**，见 `frontend/LICENSE.md`）。用户明确要求保持 ai_story 的界面交互方式。
- 生图模型：**只有 Mock，没接真实 API**。目前真实的图都由另一个生图 Agent 生成，再导入进来（见第 4 节）。

必读文档：`docs/工作台使用说明.md`、`docs/病例卡格式.md`、`docs/生图任务-素材提取.md`、`docs/设计方案-v2-healthcaregame.md`。

## 2. 怎么跑

```powershell
cd E:\Project\manga-factory\frontend; npm run build          # 改了前端才需要
cd E:\Project\manga-factory\backend; ..\.venv\Scripts\python manage.py runserver 127.0.0.1:8100
```

- 浏览器打开 http://127.0.0.1:8100 。不要用 localhost:3000，那是已经停掉的 ai_story 原版前端。
- 后端改动后要重启 runserver（预览配置 `.claude/launch.json` 里的 "workbench" 带了 `--noreload`）。
- 测试：`cd backend; ..\.venv\Scripts\python manage.py test studio`，24 个，全部通过。
- Windows 环境的坑：Python 用 uv 管理的 3.11，路径 `.venv`。系统 Python 是 3.15，不要用。

## 3. 当前状态（lmx-liver 测试病例）

- 病例卡 `cases/lmx-liver/case-card.json` 已导入，共 24 个画面、9 个角色。
- 生图 Agent 交付的 83 张素材已导入并定稿：7 位虚构演员及其姿态、患者 8 个状态、家属、45 件器械、5 个空场景。原图在 `inbox/assets/_imported/`，旁边的 `.txt` 记录了来源和提示词。
- 24 个画面已用这些真实素材重新拼版，并各生成 1 张 Mock 候选图，没有缺资产。
- 素材质量已抽查：透明抠图干净，人物全身，同一人物的各姿态一致。

## 4. 下一步要做的（用户还没选先做哪个，开工前先问一句）

### A. 把「AI 重绘」交给生图 Agent（推荐先做）

现在第 6 步是 Mock，只把拼版草图柔化一下，出不了成品。做法和素材提取那次一样：

1. 写一个导出命令，例如 `manage.py export_redraw_jobs lmx-liver --out ../inbox/redraw_jobs`。每个画面输出：
   - 拼版草图 `draft.png`；
   - 各参考资产的定稿图，按参考图编号；
   - 提示词：现成的是 `services/prompt_builder.py` 里的 `build_collage_prompt(shot, draft_path)`；
   - `job.json`：shot id、`target_dir`、尺寸 1672×941、游戏遮挡区（左上 30%×40% 是监护区，右侧 33% 是答题栏，都要保持简洁）、临床核对清单 `shot.checklist`。
2. 写一份给生图 Agent 的任务说明（参照 `docs/生图任务-素材提取.md` 的写法），说清楚每个画面生成什么、放回哪里。约定放回 `inbox/redraw/<shot_id>[-n].png`。
3. 写一个导入命令，把这些图存成对应画面的候选图（Candidate）。可以新建一个 `kind="external"` 的 GenerationBatch，provider 记为 `external-agent`；存图逻辑参考 `services/runner.py` 的 `_store_candidate`。导入后用户在节点画布上审核、定稿，然后用「导出定稿」写到游戏目录结构。
4. 补测试。

### B. 调拼版摆位

`services/compose.py` 的 `CAMERA_PRESETS` 目前只是粗略比例。问题：病房里患者没有躺在床上；手术室里患者太小，飘在台上；医生站在手术台前面而不是旁边；术野和器械浮在空中。真实素材的尺寸、比例和占位图不一样，需要对着每张场景锚点图里床和台子的实际位置重新调。改完后用下面的脚本重拼并查看草图（`node_order`、`question_number` 用来挑画面）：

```powershell
cd backend; ..\.venv\Scripts\python manage.py shell -c "from studio.models import Case; from studio.services.compose import compose_shot; [compose_shot(s, relayout=True) for s in Case.objects.get(code='lmx-liver').shots.all()]"
```

患者素材是横躺的整张图，它的比例决定在床上的摆放效果。

### C. 以后再做

- 接入真实生图 API。用户倾向 Gemini 图像或豆包 Seedream，还没定；API Key 由用户自己填进 `.env`。
- 病例卡里的 `alternatives`（备选构图）目前不生成。
- 演员目前是虚构人物，以后拿到真人肖像授权后，替换定稿图即可，病例卡不用改。
- 前端弹窗没有适配深色主题。

## 5. 规矩（一定遵守）

- healthcaregame 里有**真实患者资料和照片**：`现实场景实拍图…` 目录以及病历类文件，绝不能发送给任何外部服务。素材库里标为「待审核」的图，后端会拒绝发给外部模型，这道保护不要去掉。
- 用户没说提交就不提交、不推送；`.env` 不能提交。
- `frontend/` 受 CC BY-NC-SA 4.0 约束，署名不能删；后端是自己写的，不含 ai_story 代码。
- 用户用中文交流，偏好「先做出来再看」，回答里少用术语。
