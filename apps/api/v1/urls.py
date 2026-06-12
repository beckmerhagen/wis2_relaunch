# apps/api/v1/urls.py

from django.http import JsonResponse
from django.urls import path

def not_implemented(request, *args, **kwargs):
    return JsonResponse({"detail": "v1 not implemented yet."}, status=501)

urlpatterns = [
    path("", not_implemented, name="v1-root"),
]