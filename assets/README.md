# 定稿素材（资产锚点原图）

`assets/<病例>/` 里是生图 Agent 交付、已经在工作台定稿的素材原图，文件名就是资产编号：
`<code>.png`（主资产）、`<code>@<差分>.png`（姿态 / 状态），旁边的 `.txt` 记录来源画面和提示词。

数据库（`backend/data/studio.sqlite3`）和 `backend/media/` 已经一起提交，拉下来即是当前状态，一般不需要再导入。
如果换了新的空数据库，可以这样把素材重新导入并定稿：

```powershell
cd backend
..\.venv\Scripts\python manage.py import_asset_anchors ..\assets\lmx-liver --case lmx-liver
```

（不要加 `--move`，否则会把仓库里的文件移走。）
