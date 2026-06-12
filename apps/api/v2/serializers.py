# serializers.py
from datetime import datetime, timezone, timedelta
from enum import IntEnum
from typing import Any, Iterable, Optional
from enum import IntEnum

from rest_framework import serializers
from apps.wis.models import Gauge, Water, Region, Measurement, Forecast

# --- Hilfs-Codes/Utils ---

class UnitCode(IntEnum):
    mm     = 0   # Millimeter
    cm     = 1   # Zentimeter (Wert wird in mm transportiert)
    cDeci  = 2   # °C * 10
    m3_s   = 3   # m³/s
    m      = 4   # Meter (Wert in mm transportiert)
    m_NN   = 5   # m+NN (Wert in mm transportiert)
    m_PNP  = 6   # m+PNP (Wert in mm transportiert)
    sec    = 7   # Sekunden
    mm_h   = 8   # mm/h
    m_s    = 9   # m/s
    m3     = 10  # m³ (Volumen)
    mS_cm  = 11  # mS/cm
    uS_cm  = 12  # µS/cm
    FNU    = 13  # Trübung
    pct    = 14  # Prozent
    mg_l   = 15  # mg/l
    # → bei Bedarf hier weiter ergänzen

# Roh-Unit-Normalisierung (Aliases zusammenführen)
UNIT_NORMALIZE = {
    None: None,
    "": None,
    "--": None,
    "mm": "mm",
    "cm": "cm",
    "m": "m",
    "m+NN": "m+NN",
    "m+PNP": "m+PNP",
    "°C": "°C",
    "Grad": "°C",
    "m³/s": "m³/s",
    "m³": "m³",
    "m/s": "m/s",
    "mm/h": "mm/h",
    "s": "s",
    "FNU": "FNU",
    "mS/cm": "mS/cm",
    "µS/cm": "µS/cm",
    "mg/l": "mg/l",
    "%": "%",
}

# Mapping Normalform → Code
UNIT_CODE = {
    "mm":   UnitCode.mm,
    "cm":   UnitCode.cm,
    "°C":   UnitCode.cDeci,
    "m³/s": UnitCode.m3_s,
    "m":    UnitCode.m,
    "m+NN": UnitCode.m_NN,
    "m+PNP":UnitCode.m_PNP,
    "s":    UnitCode.sec,
    "mm/h": UnitCode.mm_h,
    "m/s":  UnitCode.m_s,
    "m³":   UnitCode.m3,
    "mS/cm":UnitCode.mS_cm,
    "µS/cm":UnitCode.uS_cm,
    "FNU":  UnitCode.FNU,
    "mg/l": UnitCode.mg_l,
    "%":    UnitCode.pct,
}


def norm_unit(raw: str | None) -> str | None:
    if raw is None:
        return None
    s = str(raw).replace("Â", "").strip()
    return UNIT_NORMALIZE.get(s, s)  # unbekanntes bleibt erhalten


class Unit(IntEnum):
    mm = 0
    cm = 1
    cDeci = 2  # °C * 10

class Tide(IntEnum):
    LW = 0
    HW = 1

LEVEL_CODES = {"OBW","UBW","PNP_NHN","SKN_NHN","SKN_PNP","MHW","MNW","MHWI","MNWI"}

def to_epoch(dt) -> int:
    if isinstance(dt, (int, float)):
        return int(dt)
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.astimezone(timezone.utc).timestamp())

def cm_to_mm(v: float) -> int: return round(float(v) * 10.0)
def m_to_mm(v: float) -> int:  return round(float(v) * 1000.0)
def temp_to_deci_c(v: float) -> int: return round(float(v) * 10.0)
def round_coord(x: float, d: int = 5) -> Optional[float]:
    try:
        return round(float(x), d)
    except Exception:
        return None

TREND_MAP = {
    None: 0,          # 0 = stabil/keine Info
    "stabil": 0,
    "steigend": 1,    # 1 = steigend
    "fallend": -1,    # -1 = fallend
}


# serializers.py oder utils.py

UNIT_MAP = {
    # Zeit
    "s": "s",             # Sekunden

    # Niederschlag / Wasserstand
    "mm": "mm",
    "cm": "cm",
    "m": "m",
    "m+NN": "m+NN",       # Meter über Normalnull
    "m+PNP": "m+PNP",     # Meter über Pegelnullpunkt

    # Durchfluss / Volumen
    "m³": "m³",
    "m³/s": "m³/s",

    # Geschwindigkeit
    "m/s": "m/s",

    # Temperatur
    "°C": "°C",
    "Grad": "°C",         # normalize auf °C

    # Trübung
    "FNU": "FNU",         # Formazin Nephelometric Units

    # Leitfähigkeit
    "mS/cm": "mS/cm",
    "µS/cm": "µS/cm",

    # Konzentrationen
    "mg/l": "mg/l",

    # Intensität / Rate
    "mm/h": "mm/h",       # Niederschlagsintensität
    "%": "%",             # Luftfeuchte

    # Dummy / unbekannt
    None: None,
    "--": None,
}


class CompactSerializer(serializers.Serializer):
    """Entfernt None-Felder und unterstützt ?fields=... am Top-Level"""
    def to_representation(self, instance):
        data = super().to_representation(instance)
        def strip_none(x: Any):
            if isinstance(x, dict):
                return {k: strip_none(v) for k, v in x.items() if v is not None}
            if isinstance(x, list):
                return [strip_none(i) for i in x if i is not None]
            return x
        data = strip_none(data)
        req = self.context.get("request")
        if req:
            fields = req.query_params.get("fields")
            if fields:
                keep = {f.strip() for f in fields.split(",")}
                data = {k: v for k, v in data.items() if k in keep}
        return data

# --- Simple Stammdaten-Serializer (für /api/waters, /api/regions) ---
class RegionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Region
        fields = ["id", "code", "name"]

class WaterSerializer(serializers.ModelSerializer):
    region = RegionSerializer()
    class Meta:
        model = Water
        fields = ["id", "name", "region"]

# --- Kompakte Gauges ---
class GaugeListSerializer(CompactSerializer):
    id  = serializers.IntegerField()
    n   = serializers.CharField(source="name")
    lat = serializers.SerializerMethodField()
    lon = serializers.SerializerMethodField()
    wkm = serializers.SerializerMethodField()
    w   = serializers.IntegerField(source="water.id")
    r   = serializers.CharField(source="water.region.code")
    ref = serializers.SerializerMethodField()

    def get_lat(self, obj: Gauge) -> Optional[float]:
        return round_coord(getattr(obj, "latitude", None))

    def get_lon(self, obj: Gauge) -> Optional[float]:
        return round_coord(getattr(obj, "longitude", None))

    def get_wkm(self, obj: Gauge) -> Optional[float]:
        v = getattr(obj, "water_km", None)
        try:
            return float(v) if v not in (None, "") else None
        except Exception:
            return None

    def get_ref(self, obj: Gauge) -> Optional[int]:
        ref = getattr(obj, "reference", None)
        if not ref:
            return None
        MAP = {"PNP": 1, "LAT": 2, "NAP": 3, "MSL": 4, "SKN": 5}
        return MAP.get(str(ref).upper())

class GaugeDetailSerializer(CompactSerializer):
    id  = serializers.IntegerField()
    n   = serializers.CharField(source="name")
    lat = serializers.SerializerMethodField()
    lon = serializers.SerializerMethodField()
    wkm = serializers.SerializerMethodField()
    w   = serializers.IntegerField(source="water.id")
    r   = serializers.CharField(source="water.region.code")
    sig = serializers.SerializerMethodField()
    m   = serializers.SerializerMethodField()
    tf  = serializers.SerializerMethodField()
    ref = serializers.SerializerMethodField()

    def get_lat(self, obj: Gauge) -> Optional[float]:
        return round_coord(getattr(obj, "latitude", None))

    def get_lon(self, obj: Gauge) -> Optional[float]:
        return round_coord(getattr(obj, "longitude", None))

    def get_wkm(self, obj: Gauge) -> Optional[float]:
        v = getattr(obj, "water_km", None)
        try:
            return float(v) if v not in (None, "") else None
        except Exception:
            return None

    def get_ref(self, obj: Gauge) -> Optional[int]:
        ref = getattr(obj, "reference", None)
        if not ref:
            return None
        MAP = {"PNP": 1, "LAT": 2, "NAP": 3, "MSL": 4, "SKN": 5}
        return MAP.get(str(ref).upper())
    
    # sig: von Liste[ [type, value] ] -> Liste[ {t, v} ]
    def get_sig(self, obj):
        levels = getattr(obj, "sig_levels", None)        # ← bevorzugt Liste
        if levels is None:
            rel = getattr(obj, "significant_levels", None)
            if rel is None: return None
            levels = rel.all() if hasattr(rel, "all") else rel
        if not levels: return None
        out = []
        for s in levels:
            t   = getattr(s, "type", None)
            if not t: continue
            unit= getattr(s, "unit", None)
            val = getattr(s, "value", None)
            if val is None: continue
            if unit == "min": v = round(float(val))
            elif unit == "m": v = m_to_mm(val)
            elif unit == "cm": v = cm_to_mm(val)
            else: v = round(float(val))
            out.append({"t": t, "v": v})
        return out or None

    # m
    def get_m(self, obj):
        # vom View vorgegebene Listen nutzen, sonst Fallback
        ms = getattr(obj, "latest_measurements_sliced", None) \
            or getattr(obj, "all_measurements", None)
        if ms is None:
            rel = getattr(obj, "measurement_set", None)
            if rel is None:
                return None
            ms = rel.all() if hasattr(rel, "all") else rel
        if not ms:
            return None

        out = []
        for me in ms:
            param = getattr(me, "parameter", None)
            code  = getattr(param, "code", None) or "W"

            raw_unit = getattr(me, "unit", None) or getattr(param, "unit", None)
            u_norm   = norm_unit(raw_unit)

            val = getattr(me, "value", None)
            ts  = getattr(me, "timestamp", None)
            tr  = TREND_MAP.get(getattr(me, "trend", None), 0)
            if val is None or ts is None:
                continue

            # Standard-Normierungen:
            # - Längen geben wir in 'v' immer als mm weiter (außer explizit m³/s, m/s etc.)
            # - Temperatur als °C*10
            # - Durchfluss m³/s unverändert (float)
            # - Rest: float/int direkt
            if u_norm == "°C":
                u_code = UnitCode.cDeci
                v = temp_to_deci_c(val)  # °C → °C*10 (int)
            elif u_norm == "cm":
                u_code = UnitCode.cm
                v = cm_to_mm(val)        # cm → mm
            elif u_norm == "m":
                u_code = UnitCode.m
                v = m_to_mm(val)         # m → mm
            elif u_norm == "m+NN":
                u_code = UnitCode.m_NN
                v = m_to_mm(val)         # m über NN → mm
            elif u_norm == "m+PNP":
                u_code = UnitCode.m_PNP
                v = m_to_mm(val)         # m über PNP → mm
            elif u_norm == "mm":
                u_code = UnitCode.mm
                v = round(float(val))    # schon mm
            elif u_norm == "m³/s":
                u_code = UnitCode.m3_s
                v = float(val)           # m³/s
            elif u_norm == "m/s":
                u_code = UnitCode.m_s
                v = float(val)
            elif u_norm == "mm/h":
                u_code = UnitCode.mm_h
                v = float(val)
            elif u_norm == "m³":
                u_code = UnitCode.m3
                v = float(val)
            elif u_norm == "mS/cm":
                u_code = UnitCode.mS_cm
                v = float(val)
            elif u_norm == "µS/cm":
                u_code = UnitCode.uS_cm
                v = float(val)
            elif u_norm == "FNU":
                u_code = UnitCode.FNU
                v = float(val)
            elif u_norm == "mg/l":
                u_code = UnitCode.mg_l
                v = float(val)
            elif u_norm == "%":
                u_code = UnitCode.pct
                v = float(val)
            elif u_norm == "s":
                u_code = UnitCode.sec
                v = int(val)
            else:
                # Unbekannt/leer → als mm (0) abbilden oder überspringen.
                # Hier: konservativ als Rohwert (mm) kodieren:
                u_code = UnitCode.mm
                v = round(float(val))

            out.append({
                "c":  code,           # Messcode (W, Q, WT, …)
                "ts": to_epoch(ts),   # Unix-Sekunden
                "v":  v,              # normierter Wert (siehe oben)
                "u":  int(u_code),    # codierte Einheit (siehe UnitCode)
                "tr": tr,             # Trend: 1 / 0 / -1
            })

        return out or None

    # tf
    def get_tf(self, obj):
        rel = getattr(obj, "future_forecasts", None) or getattr(obj, "forecasts", None)
        tf = rel.all() if hasattr(rel, "all") else rel
        if not tf:
            return None

        out = []
        for it in tf:
            ts = getattr(it, "timestamp", None)
            ttp = getattr(it, "tide_type", None)
            val = getattr(it, "value", None)  # darf None sein!

            # Timestamp + Tide-Type sind Pflicht; Value ist optional
            if ts is None or ttp is None:
                continue

            k = 1 if str(ttp) == "HW" else 0

            # Nur konvertieren, wenn val nicht None ist; sonst v=None durchreichen
            v = None if val is None else cm_to_mm(val)

            out.append({"ts": to_epoch(ts), "v": v, "k": k})
        return out or None