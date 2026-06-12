
import os
import csv
import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand
from wis.models import Gauge, Forecast, MeasurementParameter, Water, Region, Agency, Adapter

class Command(BaseCommand):
    help = 'Importiert niederländische Gezeitenvorhersagen aus XML-Dateien und ergänzt Geo-Daten aus CSV'

    def add_arguments(self, parser):
        parser.add_argument('--path', type=str, required=True, help='Pfad zum Verzeichnis mit XML-Dateien')
        parser.add_argument('--geo', type=str, required=False, help='Pfad zur CSV-Datei mit Geo-Daten (Tab-separiert)')

    def handle(self, *args, **options):
        path = options['path']
        geo_path = options.get('geo')

        if not os.path.isdir(path):
            self.stderr.write("Verzeichnis ungültig.")
            return

        geo_data = {}
        if geo_path and os.path.isfile(geo_path):
            with open(geo_path, newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f, delimiter='\t')
                for row in reader:
                    key = row.get('adapterKey') or row.get('adapterkey')
                    if key:
                        geo_data[key.strip()] = {
                            "lat": float(row['latitude']) if row.get('latitude') else None,
                            "lon": float(row['longitude']) if row.get('longitude') else None
                        }

        region, _ = Region.objects.get_or_create(code="NL", defaults={"name": "Niederlande"})
        water, _ = Water.objects.get_or_create(name="Nordsee", region=region)
        agency, _ = Agency.objects.get_or_create(name="Rijkswaterstaat", defaults={"country": "NL"})
        adapter, _ = Adapter.objects.get_or_create(code="getij", defaults={"description": "Gezeiten Niederlande"})
        parameter, _ = MeasurementParameter.objects.get_or_create(code="tide_height", defaults={"unit": "cm", "description": "Gezeitenhöhe"})

        count_forecasts = 0
        count_gauges = 0

        for fname in os.listdir(path):
            if not fname.endswith(".xml"):
                continue

            parts = fname.split("-")
            if len(parts) < 3:
                continue
            raw_adapter_key = parts[1].strip()
            adapter_key = raw_adapter_key

            fpath = os.path.join(path, fname)
            tree = ET.parse(fpath)
            root = tree.getroot()

            location = root.findtext("location")
            source = root.findtext("source")
            values = root.find("values")

            if not location or values is None:
                continue

            coords = geo_data.get(adapter_key, {})

            gauge, created = Gauge.objects.get_or_create(
                adapter_key=adapter_key,
                defaults={
                    "name": location,
                    "adapter": adapter,
                    "agency": agency,
                    "water": water,
                    "latitude": coords.get("lat"),
                    "longitude": coords.get("lon")
                }
            )
            if created:
                count_gauges += 1
            elif not gauge.latitude and coords.get("lat"):
                gauge.latitude = coords.get("lat")
                gauge.longitude = coords.get("lon")
                gauge.save()

            for val in values.findall("value"):
                dt_str = val.findtext("datetime")
                tide = val.findtext("tide")
                height = val.findtext("val")

                if not dt_str or not tide or not height:
                    continue

                try:
                    local_dt = datetime.strptime(dt_str.strip(), "%Y%m%d%H%M").replace(tzinfo=ZoneInfo("Etc/GMT-1"))
                    timestamp = local_dt.astimezone(ZoneInfo("UTC"))
                    value = round(float(height.strip()))
                    trend = "high" if tide.strip().upper() == "HW" else "low"
                except Exception:
                    continue

                Forecast.objects.update_or_create(
                    gauge=gauge,
                    parameter=parameter,
                    timestamp=timestamp,
                    defaults={
                        "value": value,
                        "source": source or "getij.nl",
                        "trend": trend
                    }
                )
                count_forecasts += 1

        self.stdout.write(f"Import abgeschlossen: {count_gauges} Pegel, {count_forecasts} Vorhersagen.")
