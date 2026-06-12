# apps/api/v2/urls.py (router variant)

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from apps.api.v2.views import GaugeViewSet, WaterViewSet, RegionViewSet  # if moved

router = DefaultRouter()
router.register(r"gauges", GaugeViewSet, basename="gauges")
router.register(r"waters", WaterViewSet, basename="waters")
router.register(r"regions", RegionViewSet, basename="regions")

urlpatterns = [path("", include(router.urls))]