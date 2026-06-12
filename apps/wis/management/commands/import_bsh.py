
import os
import datetime
from datetime import datetime, timedelta, timezone
import re
from zoneinfo import ZoneInfo
from django.core.management.base import BaseCommand
from apps.wis.models import Gauge, Forecast, SignificantWaterLevel, Water, Region, Agency, Adapter

class Command(BaseCommand):
    help = 'Importiert BSH-Gezeitenvorhersagen aus strukturierten TXT-Dateien mit MEZ-Zeiten (UTC+1) – jetzt mit klarer Trennung von Header und Daten'

    def add_arguments(self, parser):
        parser.add_argument('--path', type=str, help='Pfad zum Verzeichnis mit BSH-Textdateien')

    def handle(self, *args, **kwargs):
        path = kwargs['path']
        if not path or not os.path.exists(path):
            self.stderr.write("Pfad nicht gefunden oder ungültig.")
            return

        region, _ = Region.objects.get_or_create(code="DE-NORD", defaults={"name": "Deutschland Nordsee"})
        default_water, _ = Water.objects.get_or_create(name="Nordsee", region=region)
        agency, _ = Agency.objects.get_or_create(name="BSH", defaults={"country": "DE"})
        adapter, _ = Adapter.objects.get_or_create(code="bsh", defaults={"description": "Gezeiten BSH"})

        forecast_count = 0
        gauge_created = 0
        file_count = 0

        for fname in os.listdir(path):
            if not fname.endswith(".txt"):
                continue

            file_count += 1
            file_path = os.path.join(path, fname)

            with open(file_path, "r", encoding="latin-1") as f:
                lines = f.readlines()

            # Header- und Datenzeilen trennen
            header_lines = []
            data_lines = []
            in_header = False

            for line in lines:
                if line.startswith("I_E#"):
                    in_header = True
                elif line.startswith("LLL#"):
                    in_header = False
                if in_header:
                    header_lines.append(line)
                else:
                    data_lines.append(line)

            # Header parsen
            header = {}
            for line in header_lines:
                parts = line.strip().split("#")
                if len(parts) >= 3:
                    code = parts[0].strip()
                    value = parts[2].strip()
                    header[code] = value
       
            name = header.get("A04", "Unbenannter Pegel")
            adapter_key = header.get("A03", None)
            reference = header.get("C03", None)

            coord_raw = header.get("A08", "")
            lat, lon = parse_dms_coordinates(coord_raw)

            if not adapter_key:
                continue

            # Gauge erzeugen oder aktualisieren
            gauge_defaults = {
                "name": name,
                "adapter": adapter,
                "agency": agency,
                "water": default_water,
                "latitude": lat,
                "longitude": lon,
            }
            if reference in dict(Gauge._meta.get_field("reference").choices):
                gauge_defaults["reference"] = reference

            gauge, created = Gauge.objects.update_or_create(
                adapter_key=adapter_key,
                defaults=gauge_defaults
            )

            if created:
                gauge_created += 1

            # Signifikante Wasserstände speichern
            def save_level(code, level_type, unit="cm", transform=lambda x: float(x.replace(",", ".").replace("- ", "-")) * 100):
                raw = header.get(code)
                if raw:
                    try:
                        val = transform(raw.strip())
                        SignificantWaterLevel.objects.update_or_create(
                            gauge=gauge,
                            type=level_type,
                            defaults={"value": val, "unit": unit}
                        )
                    except Exception as e:
                        self.stderr.write(f"Fehler bei {code}/{level_type}: {e}")

            save_level("D01", "PNP_NHN")
            save_level("D02", "SKN_NHN")
            save_level("D03", "SKN_PNP")
            save_level("G01", "MHW")
            save_level("G02", "MNW")
            save_level("F01", "MHWI", unit="min", transform=lambda x: int(x.split(":")[0]) * 60 + int(x.split(":")[1]))
            save_level("F02", "MNWI", unit="min", transform=lambda x: int(x.split(":")[0]) * 60 + int(x.split(":")[1]))

            # Gezeitenvorhersagen einlesen
            for line in data_lines:
                if not (line.startswith("VB2#") or line.startswith("VB1#")):
                    continue
                parts = line.strip().split("#")

                try:
                    # Beispielwerte
                    date_str = parts[5].strip().replace(" ","0")     # z. B. "8. 8.2025"
                    time_str = parts[6].strip().replace(" ","0")     # z. B. "20:40"
                    tz_str = parts[10].strip().replace(" ","0")      # z. B. "+ 1:00"

                    # Zusammenführen
                    dt_str = f"{date_str} {time_str}"
                    dt_local = datetime.strptime(dt_str, "%d.%m.%Y %H:%M")

                    # Zeitzonenoffset berechnen
                    sign = 1 if "+" in tz_str else -1
                    hours_offset = int(tz_str.replace("+", "").replace("-", "").split(":")[0])
                    utc_offset = timedelta(hours=sign * hours_offset)

                    # In UTC konvertieren
                    dt_utc = (dt_local - utc_offset).replace(tzinfo=timezone.utc)
                
                    tide_code = parts[3].strip()
                    tide_type = "HW" if tide_code == "H" else "LW"

                    if line.startswith("VB2#"):
                        value_raw = parts[7].strip().replace(",", ".")
                        value = int(float(value_raw) * 100) if value_raw else None
                    else:  # VB1
                        value = None

                    Forecast.objects.update_or_create(
                        gauge=gauge,
                        timestamp=dt_utc,
                        defaults={"value": value, "tide_type": tide_type}
                    )
                    forecast_count += 1

                except Exception as e:
                    self.stderr.write(f"Fehler beim Verarbeiten der Zeile: {line.strip()} – {e}")
                    continue

        self.stdout.write(f"{file_count} Dateien verarbeitet.")
        self.stdout.write(f"{gauge_created} neue Pegel angelegt.")
        self.stdout.write(f"{forecast_count} Vorhersagen importiert.")

def parse_dms_coordinates(dms_str):
    try:
        lat_match = re.search(r"(\d+)°(\d+)'(\d+)?''([NS])", dms_str)
        lon_match = re.search(r"(\d+)°(\d+)'(\d+)?''([EW])", dms_str)

        def convert(match):
            deg = int(match.group(1))
            min = int(match.group(2))
            sec = int(match.group(3) or 0)
            hemi = match.group(4)
            val = deg + min / 60 + sec / 3600
            return -val if hemi in ['S', 'W'] else val

        lat = convert(lat_match) if lat_match else None
        lon = convert(lon_match) if lon_match else None
        return lat, lon
    except:
        return None, None
