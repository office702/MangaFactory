from pathlib import Path

from django.urls import path
from django.views.generic import TemplateView

STATIC_DIR = Path(__file__).resolve().parent / "static" / "studio"


class Workbench(TemplateView):
    template_name = "studio/index.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # Cache-bust the static files whenever they change.
        ctx["asset_version"] = int(max((p.stat().st_mtime for p in STATIC_DIR.glob("*")), default=0))
        return ctx


urlpatterns = [path("", Workbench.as_view(), name="workbench")]
