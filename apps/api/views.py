# apps/api/views.py
from django.http import JsonResponse
from django.urls import reverse

def api_index(request):
    """
    Sehr schlanke Root-Antwort für /api/ – listet Versionen & Doku auf.
    """
    # reverse() funktioniert, wenn die URLs wie oben namespaced sind.
    data = {
        "versions": {
            "v1": request.build_absolute_uri(reverse("v1:api-root")),
            "v2": request.build_absolute_uri(reverse("v2:api-root")),
        },
        "schema": request.build_absolute_uri(reverse("schema")),
        "docs": request.build_absolute_uri(reverse("swagger-ui")),
        "redoc": request.build_absolute_uri(reverse("redoc")),
    }
    return JsonResponse(data)