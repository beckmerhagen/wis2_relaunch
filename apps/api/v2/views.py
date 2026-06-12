# apps/api/v2/views.py

from datetime import timedelta
from datetime import datetime, time as dt_time, timezone as dt_timezone
from django.http import Http404
from django.utils import timezone
from django.db.models import Prefetch
from rest_framework import viewsets, filters as drf_filters
from rest_framework.response import Response
from rest_framework.permissions import AllowAny
from django_filters.rest_framework import DjangoFilterBackend

from apps.wis.models import Gauge, Water, Region, Measurement, Forecast
from .serializers import (
    GaugeListSerializer,
    GaugeDetailSerializer,
    WaterSerializer,
    RegionSerializer,
)
from apps.wis.filters import GaugeFilter


class GaugeViewSet(viewsets.ReadOnlyModelViewSet):
    """
    /api/gauges/ (LIST)
      - Filter: ?q=..., ?water=..., ?mode=level|tide
      - Ordering: ?ordering=name|water_km|-water_km|id
      - Paging: DRF-Standard (limit/offset) falls aktiviert
      - Feldauswahl: ?fields=...

    /api/gauges/{id}/ (DETAIL)
      - Zeitfenster: ?hours=12..336  (ab jetzt)
                     ?days=1..14     (ab jetzt, default 6)
    """
    permission_classes = [AllowAny]
    queryset = Gauge.objects.select_related("water__region")

    # Filter / Ordering aktivieren
    filter_backends = [DjangoFilterBackend, drf_filters.OrderingFilter]
    filterset_class = GaugeFilter
    ordering_fields = ["id", "name", "water_km"]
    ordering = ["name"]

    def get_serializer_class(self):
        return GaugeDetailSerializer if self.action == "retrieve" else GaugeListSerializer

    # -------- Zeitfenster ab jetzt --------
    def _window(self):
        """
        Zeitfenster für die Detail-Ansicht.
        - ?hours=12..336  -> ab jetzt für 'hours' Stunden (Vorrang)
        - ?days=1..14     -> ab jetzt für 'days' Tage
        - Default         -> ab jetzt + 6 Tage
        """
        qp = self.request.query_params

        # 1) hours (hat Vorrang), robust parsen
        if "hours" in qp:
            try:
                hours = max(12, min(24 * 14, int(qp["hours"])))
            except Exception:
                hours = 6 * 24
            start_utc = timezone.now()
            end_utc = start_utc + timedelta(hours=hours)
            return start_utc, end_utc

        # 2) days ab jetzt
        try:
            days = max(1, min(14, int(qp.get("days", 6))))
        except Exception:
            days = 6

        start_utc = timezone.now()
        end_utc = start_utc + timedelta(days=days)
        return start_utc, end_utc

    # -------- Detail-Objekt mit Prefetch --------
    def get_object(self):
        pk = self.kwargs.get("pk")
        if pk is None:
            raise Http404("Missing pk")

        start_utc, end_utc = self._window()

        try:
            obj = (
                Gauge.objects
                .select_related("water__region")
                .prefetch_related(
                    # Nur Forecasts im Zeitfenster [start_utc, end_utc)
                    Prefetch(
                        "forecasts",
                        queryset=Forecast.objects
                            .filter(timestamp__gte=start_utc, timestamp__lt=end_utc)
                            .order_by("timestamp"),
                    ),
                    # Messungen alle laden, später in Python auf 32 begrenzen
                    Prefetch(
                        "measurement_set",
                        queryset=Measurement.objects.order_by("-timestamp"),
                        to_attr="latest_measurements",
                    ),
                    "significant_levels",
                )
                .get(pk=pk)
            )
        except Gauge.DoesNotExist:
            raise Http404("Gauge not found")

        # In Python auf 32 kappen (kein Slice im QuerySet → kompatibel für spätere Filterungen)
        obj.latest_measurements_sliced = (getattr(obj, "latest_measurements", None) or [])[:32]
        return obj

    # -------- LIST mit Filter/Ordering/Paging --------
    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())  # wichtig!
        page = self.paginate_queryset(qs)
        if page is not None:
            ser = self.get_serializer(page, many=True, context={"request": request})
            return self.get_paginated_response(ser.data)
        ser = self.get_serializer(qs, many=True, context={"request": request})
        return Response(ser.data)

    # -------- DETAIL --------
    def retrieve(self, request, *args, **kwargs):
        obj = self.get_object()
        ser = self.get_serializer(obj, context={"request": request})
        return Response(ser.data)


class WaterViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    queryset = Water.objects.select_related("region").all()
    serializer_class = WaterSerializer


class RegionViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    queryset = Region.objects.all()
    serializer_class = RegionSerializer