# filters.py
import django_filters as df
from django.db.models import Q
from django.db.models.functions import Lower, Collate
from .models import Gauge


class GaugeFilter(df.FilterSet):
    """
    Filter für /api/gauges/
    - ?q=...     Freitext über Gauge.name und Water.name
    - ?water=... Gewässer-ID (Zahl) oder Gewässer-Name
    - ?mode=...  "level" (Binnenpegel, water_km vorhanden)
                 "tide"  (Gezeitenpegel, water_km NULL)
    """

    q     = df.CharFilter(method="filter_q")
    water = df.CharFilter(method="filter_water")
    mode  = df.CharFilter(method="filter_mode")

    class Meta:
        model = Gauge
        fields = []  # alles über Methoden

    # Freitext-Suche in Pegel- und Gewässernamen
    def filter_q(self, queryset, name, value):
        term = (value or "").strip()
        if not term:
            return queryset

        term_lc = term.lower()

        return queryset.annotate(
            name_c=Collate(Lower("name"), "C"),
            water_name_c=Collate(Lower("water__name"), "C"),
        ).filter(
            Q(name_c__contains=term_lc) |
            Q(water_name_c__contains=term_lc)
        )

    # Filter nach Gewässer-ID oder Gewässernamen
    def filter_water(self, queryset, name, value):
        v = (value or "").strip()
        if not v:
            return queryset
        # Zahl → als ID interpretieren
        if v.isdigit():
            return queryset.filter(water_id=int(v))
        # sonst Gewässername
        return queryset.filter(
            Q(water__name__iexact=v) |
            Q(water__name__icontains=v)
        )

    # Filter nach Pegel-Typ (Binnen oder Tide)
    def filter_mode(self, queryset, name, value):
        v = (value or "").lower()
        if v == "level":
            return queryset.filter(water_km__isnull=False)
        if v == "tide":
            return queryset.filter(water_km__isnull=True)
        return queryset