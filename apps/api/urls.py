# apps/api/urls.py

from django.urls import include, path
from .views import api_index

urlpatterns = [
    path("", api_index, name="api-index"),   # /api/ -> kleine JSON-Startseite
    path("v1/", include(("apps.api.v1.urls", "api-v1"), namespace="v1")),
    path("v2/", include(("apps.api.v2.urls", "api-v2"), namespace="v2")),
    # v2 zusätzlich als Default verfügbar machen:
    path("", include("apps.api.v2.urls")),
]