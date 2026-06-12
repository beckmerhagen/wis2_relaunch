# apps/wis/urls.py

from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import GaugeViewSet, WaterViewSet, RegionViewSet

router = DefaultRouter()
router.register(r"gauges", GaugeViewSet)
router.register(r"waters", WaterViewSet)
router.register(r"regions", RegionViewSet)

urlpatterns = router.urls