from django.contrib import admin

from . import models

for m in (models.TopicType, models.StylePreset, models.LayoutProfile, models.Case, models.LibraryImage,
          models.Asset, models.NodeShot, models.GenerationBatch, models.Candidate, models.ReviewAnnotation):
    admin.site.register(m)
