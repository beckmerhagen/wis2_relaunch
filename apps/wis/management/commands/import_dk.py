import os
import datetime
import re
import pytz

from zoneinfo import ZoneInfo
from django.core.management.base import BaseCommand
from apps.wis.models import Gauge, Forecast, SignificantWaterLevel, Water, Region, Agency, Adapter


def extract_decimal_coordinates(metadata):
    lat = None
    lon = None

    lat_line = metadata.get("Latitude", "")
    lon_line = metadata.get("Longitude", "")

    lat_match = re.search(r"=\s*([+-]?\d+\.\d+)", lat_line)
    lon_match = re.search(r"=\s*([+-]?\d+\.\d+)", lon_line)

    if lat_match:
        lat = float(lat_match.group(1))
    if lon_match:
        lon = float(lon_match.group(1))

    return lat, lon


def resolve_timezone(metadata: dict) -> datetime.tzinfo:
    """
    Extrahiert die UTC-Zeitverschiebung aus einer Zeichenkette wie:
    "West Greenlandic standard time [UTC -2 hours]"
    und gibt ein entsprechendes tzinfo-Objekt zurück.
    """
    zone_info = metadata.get("Time Zone", "")
    match = re.search(r"\[UTC *([+-]?\d+)", zone_info)
    if match:
        offset_hours = int(match.group(1))
        return datetime.timezone(datetime.timedelta(hours=offset_hours))
    else:
        # Fallback: UTC
        return pytz.UTC
    

def parse_reference_system(metadata: dict) -> str:
    """
    Gibt den normierten Referenzwert zurück: z. B. "LAT", "MSL", "HAT"
    """
    ref_line = metadata.get("Reference", "").upper()
    if "LAT" in ref_line:
        return "LAT"
    elif "MSL" in ref_line:
        return "MSL"
    elif "HAT" in ref_line:
        return "HAT"
    elif "Z0" in ref_line:
        return "Z0"
    else:
        return "UNKNOWN"


class Command(BaseCommand):
    help = 'Importiert dänische Gezeitenvorhersagen (DMI) aus Textdateien mit zonenspezifischem UTC-Konvert'

    def add_arguments(self, parser):
        parser.add_argument('--path', type=str, help='Pfad zum Verzeichnis mit DMI-Dateien')

    def handle(self, *args, **kwargs):
        path = kwargs['path']
        if not path or not os.path.exists(path):
            self.stderr.write("Pfad nicht gefunden oder ungültig.")
            return

        region, _ = Region.objects.get_or_create(code="DK-FAROE", defaults={"name": "Färöer/Dänemark"})
        default_water, _ = Water.objects.get_or_create(name="Nordatlantik", region=region)
        agency, _ = Agency.objects.get_or_create(name="DMI", defaults={"country": "DK"})
        adapter, _ = Adapter.objects.get_or_create(code="dmi", defaults={"description": "Gezeiten Dänemark"})

        gauge_created = 0
        forecast_count = 0
        file_count = 0

        for fname in os.listdir(path):
            if not fname.endswith(".txt"):
                continue

            file_path = os.path.join(path, fname)
            file_count += 1

            with open(file_path, "r", encoding="utf-8") as f:
                lines = f.readlines()

            metadata = {}
            forecasts = []

            for line in lines:
                if line.startswith("#"):
                    if ":" in line:
                        parts = line[1:].split(":", 1)
                        key = parts[0].strip()
                        value = parts[1].strip()
                        metadata[key] = value
                else:
                    parts = line.strip().split()
                    if len(parts) != 2 or not parts[0].isdigit():
                        continue
                    date_raw = parts[0]
                    time_str = date_raw[-4:]
                    date_str = date_raw[:-4]
                    height_str = parts[-1]
                    try:
                        value = int(float(height_str))

                        # Beispiel: Zeitzonen-Offset extrahieren
                        tzinfo = resolve_timezone(metadata)

                        # Beispiel-Zeiten aus der Datei (in lokaler Zeit)
                        local_dt = datetime.datetime.strptime(f"{date_str} {time_str}", "%Y%m%d %H%M")

                        # Lokale Zeit in UTC konvertieren:
                        localized = local_dt.replace(tzinfo=tzinfo)
                        utc_dt = localized.astimezone(pytz.UTC)

                        forecasts.append((utc_dt, value))
                    except Exception as e:
                        print(f"⚠️ Fehler beim Parsen der Zeile '{line.strip()}': {e}")

            if not forecasts:
                print(f"⚠️ Keine gültigen Vorhersagen gefunden in Datei: {fname}")
                continue

            name = metadata.get("Station") or os.path.splitext(fname)[0]
            adapter_key = name.replace(" ", "_")
            lat, lon = extract_decimal_coordinates(metadata)
            reference_system = parse_reference_system(metadata)

            gauge, _ = Gauge.objects.update_or_create(
                adapter_key=adapter_key,
                defaults={
                    "name": name,
                    "adapter": adapter,
                    "agency": agency,
                    "water": default_water,
                    "reference": reference_system,
                    "latitude": lat,
                    "longitude": lon
                }
            )

            for key, level_type in [
                ("LAT", "LAT_MSL"),
                ("MLWS", "MLWS_MSL"),
                ("Z0", "Z0_MSL"),
            ]:
                val = metadata.get(key)
                if val:
                    try:
                        cm_val = float(val.split()[0].replace(",", "."))
                        SignificantWaterLevel.objects.update_or_create(
                            gauge=gauge,
                            type=level_type,
                            defaults={"value": cm_val, "unit": "cm"}
                        )
                    except Exception as e:
                        print(f"⚠️ Fehler beim Einfügen von {level_type}: {e}")

            last_type = None
            for i, (timestamp, value) in enumerate(forecasts):
                try:
                    if i == 0 and len(forecasts) > 1:
                        next_value = forecasts[1][1]
                        tide_type = "LW" if value < next_value else "HW"
                    else:
                        tide_type = "HW" if last_type == "LW" else "LW"

                    Forecast.objects.update_or_create(
                        gauge=gauge,
                        timestamp=timestamp,
                        defaults={"value": value, "tide_type": tide_type}
                    )
                    forecast_count += 1
                    last_type = tide_type
                except Exception as e:
                    print(f"❌ Fehler beim Speichern Forecast ({timestamp}, {value}): {e}")

        self.stdout.write(f"{file_count} Dateien verarbeitet.")
        self.stdout.write(f"{gauge_created} neue Pegel angelegt.")
        self.stdout.write(f"{forecast_count} Vorhersagen importiert.")