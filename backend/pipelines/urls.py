from rest_framework.routers import DefaultRouter

from pipelines.views import PipelineViewSet


router = DefaultRouter()
router.register("pipelines", PipelineViewSet, basename="pipeline")

urlpatterns = router.urls
