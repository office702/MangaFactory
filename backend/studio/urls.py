from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("topic-types", views.TopicTypeViewSet, basename="topic-type")
router.register("style-presets", views.StylePresetViewSet, basename="style-preset")
router.register("layouts", views.LayoutProfileViewSet, basename="layout")
router.register("library", views.LibraryImageViewSet, basename="library")
router.register("assets", views.AssetViewSet, basename="asset")
router.register("cases", views.CaseViewSet, basename="case")
router.register("shots", views.NodeShotViewSet, basename="shot")
router.register("candidates", views.CandidateViewSet, basename="candidate")
router.register("annotations", views.ReviewAnnotationViewSet, basename="annotation")
router.register("batches", views.GenerationBatchViewSet, basename="batch")
router.register("videos", views.VideoClipViewSet, basename="video")

urlpatterns = [
    path("providers/", views.providers),
    path("video-providers/", views.video_providers),
    path("meta/", views.meta),
    path("overview/", views.overview),
    path("batches/<int:pk>/events/", views.batch_events),
    path("", include(router.urls)),
]
