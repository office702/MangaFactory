# 前端许可说明

本目录（`frontend/`）的界面改编自 [xhongc/ai_story](https://github.com/xhongc/ai_story) 的前端
（布局、导航、作品/分集卡片、节点画布组件与样式），原作品以
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/) 许可发布。

因此本目录整体同样遵循 **CC BY-NC-SA 4.0**：

- 署名：原作者 xhongc（AI Story）；
- 非商业性使用：商业用途需另行取得原作者授权；
- 相同方式共享：修改后的前端须以相同许可发布。

主要改动：去掉登录与剧本 / 视频相关页面；「作品 → 分集 → 画布」改为「病例 → 节点 → 节点画布」，
画布节点改为 节点描述 → 资产匹配 → 画面规格 → 拼版草图 → 生成候选 → 审核定稿；
新增审核标注、资产圣经、素材库、病例卡等页面，接入本项目 Django 后端（`/api/`）。

后端（`backend/`）为本项目自行编写，不含 ai_story 代码。
