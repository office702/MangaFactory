"""Web UI.

- `/` 及其他非 API 路径：Vue 前端（frontend/dist，由 `npm run build` 生成；界面改编自 AI Story）。
- `/legacy/`：早期的单文件工作台（无需构建），保留作备用。
"""
from pathlib import Path

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponse
from django.urls import path, re_path
from django.views.generic import TemplateView

STATIC_DIR = Path(__file__).resolve().parent / "static" / "studio"
FRONTEND_DIST = Path(getattr(settings, "FRONTEND_DIST", settings.REPO_DIR / "frontend" / "dist"))

NOT_BUILT = """<!doctype html><meta charset="utf-8"><title>画面工坊</title>
<body style="font-family:sans-serif;padding:40px;line-height:1.8">
<h2>前端尚未构建</h2>
<p>在仓库根目录执行：</p><pre>cd frontend
npm install   # 首次
npm run build</pre>
<p>然后刷新本页。也可以先用备用界面：<a href="/legacy/">/legacy/</a></p></body>"""


class LegacyWorkbench(TemplateView):
    template_name = "studio/index.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Cache-bust the static files whenever they change.
        ctx["asset_version"] = int(max((p.stat().st_mtime for p in STATIC_DIR.glob("*")), default=0))
        return ctx


def frontend(request, path=""):
    """Serve built files; any other path falls back to index.html (Vue history-mode routing)."""
    root = FRONTEND_DIST.resolve()
    if path:
        target = (root / path).resolve()
        if root in target.parents and target.is_file():
            return FileResponse(open(target, "rb"))
        if "." in path.rsplit("/", 1)[-1]:
            raise Http404(path)
    index = root / "index.html"
    if not index.is_file():
        return HttpResponse(NOT_BUILT)
    resp = FileResponse(open(index, "rb"), content_type="text/html; charset=utf-8")
    resp["Cache-Control"] = "no-cache"
    return resp


urlpatterns = [
    path("legacy/", LegacyWorkbench.as_view(), name="workbench-legacy"),
    re_path(r"^(?!api/|media/|admin/|static/)(?P<path>.*)$", frontend, name="workbench"),
]
