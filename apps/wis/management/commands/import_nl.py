import os
import xml.etree.ElementTree as ET
import csv
import datetime
from zoneinfo import ZoneInfo
from django.core.management.base import BaseCommand
from apps.wis.models import Gauge, Forecast, Water, Region, Agency, Adapter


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

        # Geodaten einlesen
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
        default_water, _ = Water.objects.get_or_create(name="Nordsee", region=region)
        agency, _ = Agency.objects.get_or_create(name="Rijkswaterstaat", defaults={"country": "NL"})
        adapter, _ = Adapter.objects.get_or_create(code="getij", defaults={"description": "Gezeiten Niederlande"})

        gauge_created = 0
        forecast_count = 0
        file_count = 0

        for fname in os.listdir(path):
            if not fname.endswith(".xml"):
                continue

            file_path = os.path.join(path, fname)
            file_count += 1



            try:

                parts = fname.split("-")
                if len(parts) < 3:
                    continue
                raw_adapter_key = parts[1].strip()
                adapter_key = raw_adapter_key

                tree = ET.parse(file_path)
                root = tree.getroot()

                location = root.findtext("location")

                gauge, created = Gauge.objects.update_or_create(
                    adapter_key=adapter_key,
                    defaults={
                        "name": location,
                        "adapter": adapter,
                        "agency": agency,
                        "water": default_water,
                        "reference": "NAP",
                        "latitude": geo_data.get(adapter_key, {}).get("lat"),
                        "longitude": geo_data.get(adapter_key, {}).get("lon")
                    }
                )

                if created:
                    gauge_created += 1

                for v in root.findall(".//value") or root.findall(".//values"):
                    timestamp_raw = v.findtext("datetime")
                    tide_raw = v.findtext("tide")
                    val_raw = v.findtext("val")

                    try:
                        dt = datetime.datetime.strptime(timestamp_raw.strip(), "%Y%m%d%H%M")
                        dt_utc = dt.replace(tzinfo=ZoneInfo("Europe/Amsterdam")).astimezone(ZoneInfo("UTC"))
                        # bisher:
                        # val = int(val_raw.strip())

                        # ersetzen durch:
                        try:
                            val = int(val_raw.strip())
                        except (ValueError, AttributeError):
                            # z. B. '' oder None
                            val = None
                        tide_type = "HW" if tide_raw.strip().upper() == "HW" else "LW"

                        Forecast.objects.update_or_create(
                            gauge=gauge,
                            timestamp=dt_utc,
                            defaults={"value": val, "tide_type": tide_type}
                        )
                        forecast_count += 1
                    except Exception as e:
                        self.stderr.write(f"Fehler bei {fname}: {e}")
                        continue

            except Exception as e:
                self.stderr.write(f"Fehler beim Verarbeiten von {fname}: {e}")

        self.stdout.write(f"{file_count} Dateien verarbeitet.")
        self.stdout.write(f"{gauge_created} neue Pegel angelegt.")
        self.stdout.write(f"{forecast_count} Vorhersagen importiert.")
