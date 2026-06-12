# apps/wis/management/commands/import_pegelonline.py

import json
import ssl
import urllib.request
from datetime import datetime
from dateutil import parser
from django.utils import timezone
from django.core.management.base import BaseCommand
from apps.wis.models import (
    Adapter,
    Agency,
    Region,
    Gauge,
    Measurement,
    MeasurementParameter,
    SignificantWaterLevel,
    Water,
)


class Command(BaseCommand):
    help = "Importiert Pegelonline-Daten"

    def handle(self, *args, **kwargs):
        print("Importiere Pegelonline-Daten...")

        url = (
            "https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json?"
            "includeTimeseries=true&includeCurrentMeasurement=true&includeCharacteristicValues=true"
        )

        context = ssl._create_unverified_context()
        with urllib.request.urlopen(url, context=context) as response:
            data = json.loads(response.read())

        adapter, _ = Adapter.objects.get_or_create(code="pegelonline")

        germany, _ = Region.objects.get_or_create(name="Deutschland")

        height_param, _ = MeasurementParameter.objects.get_or_create(
            code="W", defaults={"description": "Wasserstand", "unit": "cm"}
        )

        for station_data in data:
            timeseries = station_data.get("timeseries", [])

            # ⛔ Pegel ohne Wasserstand ignorieren
            has_water_level = any(ts.get("shortname") == "W" for ts in timeseries)
            if not has_water_level:
                # self.stdout.write(f"Ignoriere Pegel ohne Wasserstand: {station_data.get('shortname')}")
                continue
            
            # Wasserobjekt
            water_data = station_data.get("water", {})
            water_name = water_data.get("longname") or water_data.get("shortname")
            water, _ = Water.objects.get_or_create(name=water_name, region=germany)

            # Behörde
            agency_name = station_data.get("agency", "unbekannt")
            agency, _ = Agency.objects.get_or_create(name=agency_name, country=germany)

            # Pegel
            gauge, _ = Gauge.objects.get_or_create(
                adapter_key=station_data["uuid"],
                defaults={
                    "name": station_data.get("longname"),
                    "water": water,
                    "adapter": adapter,
                    "water_km": station_data.get("km"),
                    "longitude": station_data.get("longitude"),
                    "latitude": station_data.get("latitude"),
                    "agency": agency,

                },
            )

            # ➕ Pegelnullpunkt ergänzen (nur bei Wasserstand-Serie "W")
            timeseries = station_data.get("timeseries", [])
            for ts in timeseries:
                if ts.get("shortname") == "W":
                    gauge_zero = ts.get("gaugeZero", {})

                    if gauge_zero:
                        gauge.gauge_zero = gauge_zero.get("value")
                        gauge.gauge_zero_unit = gauge_zero.get("unit")

                        date_str = gauge_zero.get("validFrom")
                        if date_str:
                            try:
                                gauge.gauge_zero_valid_from = datetime.strptime(date_str, "%Y-%m-%d").date()
                            except ValueError:
                                pass  # optional: logging.warn("Ungültiges Datum: %s", date_str)
                    break  # nur erste passende Zeitreihe

            gauge.save()            

            # Zeitreihen durchgehen
            for ts in station_data.get("timeseries", []):
                ts_short = ts.get("shortname")
                ts_long = ts.get("longname", "")
                ts_unit = ts.get("unit", "")

                param, _ = MeasurementParameter.objects.get_or_create(
                    code=ts_short,
                    defaults={
                        "description": ts_long,
                        "unit": ts_unit,
                    }
                )

                # Aktueller Messwert


                current = ts.get("currentMeasurement")
                if current:
                    # 1) Timestamp sauber parsen -> aware machen
                    current_ts = parser.parse(current["timestamp"])
                    if timezone.is_naive(current_ts):
                        current_ts = timezone.make_aware(current_ts, timezone.get_default_timezone())

                    new_value = float(current["value"])
                    trend = None

                    existing = Measurement.objects.filter(gauge=gauge, parameter=param).first()
                    if existing and existing.timestamp:
                        # Trend nur berechnen, wenn wirklich "neuer" als der gespeicherte Datensatz
                        if existing.timestamp < current_ts:
                            old_value = float(existing.value)
                            if new_value > old_value:
                                trend = "steigend"
                            elif new_value < old_value:
                                trend = "fallend"
                            else:
                                trend = "stabil"
                        else:
                            # wenn Pegelonline mal ein älteres Datum liefert: Trend beibehalten
                            trend = existing.trend

                    # 2) Immer schreiben (create oder update)
                    Measurement.objects.update_or_create(
                        gauge=gauge,
                        parameter=param,
                        defaults={
                            "value": new_value,
                            "unit": ts_unit,
                            "timestamp": current_ts,   # <- datetime, nicht String!
                            "trend": trend,
                        },
                    )
                # Charakteristische Wasserstände
                for cv in ts.get("characteristicValues", []):
                    SignificantWaterLevel.objects.update_or_create(
                        gauge=gauge,
                        type=cv["shortname"],
                        defaults={
                            "unit": cv.get("unit", ""),
                            "value": cv["value"],
                            "timespan_start": cv.get("timespanStart"),
                            "timespan_end": cv.get("timespanEnd"),
                        },
                    )

        print("Import abgeschlossen.")