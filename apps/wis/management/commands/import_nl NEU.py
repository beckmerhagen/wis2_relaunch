# apps/wis/management/commands/import_nl.py
from __future__ import annotations

import argparse
import datetime as dt
import logging
import os
import re
from pathlib import Path
from typing import Iterable, Iterator, List, Optional, Tuple
from xml.etree import ElementTree as ET

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.timezone import make_aware
from datetime import timezone
UTC = timezone.utc

from apps.wis.models import Gauge, Forecast

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Hilfsfunktionen für robustes XML-Parsing
# ---------------------------------------------------------------------------

NUM_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")  # akzeptiert 12, -3, 4.5, 6,7

def parse_int_cm(raw: Optional[str]) -> Optional[int]:
    """
    Liefert int(cm) oder None bei leer/ungültig.
    NL-HWLW liefert i. d. R. Zentimeter.
    """
    if raw is None:
        return None
    s = raw.strip()
    if not s:
        return None
    if not NUM_RE.match(s):
        return None
    s = s.replace(",", ".")
    try:
        f = float(s)
    except ValueError:
        return None
    return int(round(f))


def parse_ts(value: str) -> dt.datetime:
    """
    Versucht eine Reihe ISO-artiger Formate.
    Gibt AWARE (UTC) zurück.
    """
    s = value.strip()
    # Beispiele: 2026-01-01T03:15:00Z, 2026-01-01 03:15, 2026-01-01T03:15
    # 1) mit 'Z'
    if s.endswith("Z"):
        s = s[:-1]
        base = dt.datetime.fromisoformat(s)
        return make_aware(base, timezone=UTC)
    # 2) ISO ohne TZ
    try:
        base = dt.datetime.fromisoformat(s)
        if base.tzinfo is None:
            base = make_aware(base, timezone=UTC)
        return base.astimezone(UTC)
    except Exception:
        pass
    # 3) Fallbacks
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M"):
        try:
            base = dt.datetime.strptime(s, fmt)
            base = make_aware(base, timezone=UTC)
            return base
        except Exception:
            continue
    raise ValueError(f"Unbekanntes Datumsformat: {value!r}")


def station_from_filename(p: Path) -> Optional[str]:
    """
    Extrahiert Stationscode aus Namen wie:
      hwlw-A12-20250101-20251231.xml
      hwlw-SCHOONHVN-20260101-20261231.xml
    """
    m = re.match(r"^hwlw-([A-Za-z0-9_]+)-\d{8}-\d{8}\.xml$", p.name)
    if m:
        return m.group(1)
    # Liberalere Variante: hwlw-CODE-...
    m2 = re.match(r"^hwlw-([A-Za-z0-9_]+)-", p.name)
    return m2.group(1) if m2 else None


def iter_value_nodes(root: ET.Element) -> Iterator[ET.Element]:
    """
    Liefert alle 'Wertknoten':
      - <value .../>
      - <values><high .../> / <low .../></values>
      - <values><HW .../> / <LW .../></values> (manche Varianten)
    """
    # 1) klassische Einzelwerte
    for n in root.findall(".//value"):
        yield n
    # 2) Kinder unter <values>
    for n in root.findall(".//values/*"):
        yield n


def extract_value_and_time(n: ET.Element) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Gibt (raw_value, raw_time, typ) zurück.
    - raw_value: aus Attribut 'value' oder Text
    - raw_time:  aus 'time', 'timestamp' oder 'datetime'
    - typ:       'HW' / 'LW' wenn Tag/Attribut das andeutet, sonst None
    """
    raw_val = n.get("value")
    if raw_val is None:
        raw_val = (n.text or "").strip() or None

    raw_time = n.get("time") or n.get("timestamp") or n.get("datetime")
    tag = (n.tag or "").lower()

    # Typheuristik
    t_attr = (n.get("type") or n.get("kind") or "").upper()
    if t_attr in {"HW", "LW"}:
        tide = t_attr
    elif tag in {"high", "hw"}:
        tide = "HW"
    elif tag in {"low", "lw"}:
        tide = "LW"
    else:
        tide = None

    return raw_val, raw_time, tide


def tide_type_to_choice(t: Optional[str]) -> Optional[str]:
    """
    Mappt HW/LW auf Forecast.tide_type-Choices.
    """
    if t == "HW":
        return "HW"
    if t == "LW":
        return "LW"
    return None


def covered_timerange(timestamps: List[dt.datetime]) -> Optional[Tuple[dt.datetime, dt.datetime]]:
    if not timestamps:
        return None
    return (min(timestamps), max(timestamps))


# ---------------------------------------------------------------------------
# Import-Logik
# ---------------------------------------------------------------------------

def find_gauge_for_station(station: str) -> Optional[Gauge]:
    """
    Sucht den Pegel. Standard: über adapter_key matchen (Stationcode).
    Falls du anders matchen willst, hier anpassen.
    """
    try:
        return Gauge.objects.get(adapter_key__iexact=station)
    except Gauge.DoesNotExist:
        return None
    except Gauge.MultipleObjectsReturned:
        # Notfalls eindeutiger machen (z. B. nach Adapter filtern)
        return Gauge.objects.filter(adapter_key__iexact=station).first()


def parse_file(xml_path: Path) -> Tuple[List[Forecast], Optional[str]]:
    """
    Parst eine NL-HWLW-XML-Datei und erzeugt Forecast-Objekte (noch ohne gauge).
    Gibt (forecasts, station_code) zurück.
    """
    try:
        root = ET.parse(xml_path).getroot()
    except Exception as e:
        raise CommandError(f"XML kann nicht gelesen werden: {xml_path}: {e}")

    station = station_from_filename(xml_path)

    items: List[Tuple[dt.datetime, Optional[int], Optional[str]]] = []
    for node in iter_value_nodes(root):
        raw_val, raw_time, tide_hint = extract_value_and_time(node)

        # Zeit ist Pflicht – ohne Zeit macht das keinen Sinn
        if not raw_time:
            continue
        try:
            ts = parse_ts(raw_time)
        except Exception:
            log.warning("Überspringe Knoten mit unlesbarer Zeit %r in %s", raw_time, xml_path.name)
            continue

        # Wert kann fehlen: None zulassen (im Modell ist value=null erlaubt)
        val_cm = parse_int_cm(raw_val)

        # Typ heuristisch
        tide_type = tide_type_to_choice(tide_hint)

        items.append((ts, val_cm, tide_type))

    # In chronologischer Reihenfolge (optional)
    items.sort(key=lambda x: x[0])

    forecasts: List[Forecast] = []
    for ts, val_cm, ttyp in items:
        fc = Forecast(
            gauge=None,               # später setzen
            timestamp=ts,
            value=val_cm,            # in cm (laut Model-Hilfe)
            tide_type=ttyp or "HW",  # Default: HW, falls unbekannt – passe an, wenn nötig
        )
        forecasts.append(fc)

    return forecasts, station


@transaction.atomic
def store_forecasts(gauge: Gauge, fcs: List[Forecast]) -> Tuple[int, int]:
    """
    Speichert Forecasts für einen Gauge. Löscht vorhandene Einträge im
    abgedeckten Zeitraum und bulk_createt die neuen.
    """
    if not fcs:
        return 0, 0

    for fc in fcs:
        fc.gauge = gauge

    tr = covered_timerange([fc.timestamp for fc in fcs])
    deleted = 0
    if tr:
        start, end = tr
        # großzügig 1 Tag Puffer
        start -= dt.timedelta(days=1)
        end += dt.timedelta(days=1)
        deleted, _ = Forecast.objects.filter(gauge=gauge, timestamp__gte=start, timestamp__lte=end).delete()

    created = Forecast.objects.bulk_create(fcs, batch_size=1000)
    return deleted, len(created)


# ---------------------------------------------------------------------------
# Management Command
# ---------------------------------------------------------------------------

class Command(BaseCommand):
    help = "Importiert NL-HWLW-XML-Dateien (HW/LW Vorhersagen) und speichert sie als Forecasts."

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        parser.add_argument(
            "--path",
            type=str,
            help="Verzeichnis mit XML-Dateien (z. B. hwlw-*.xml).",
        )
        parser.add_argument(
            "files",
            nargs="*",
            help="Optional: konkrete XML-Dateien angeben.",
        )
        parser.add_argument(
            "--station",
            type=str,
            help="Stationscode überschreiben (statt aus Dateiname zu ermitteln).",
        )
        parser.add_argument(
            "--commit",
            action="store_true",
            help="Ohne diesen Schalter wird nur ein Dry-Run gemacht.",
        )

    def handle(self, *args, **options):
        path_opt: Optional[str] = options.get("path")
        files_cli: List[str] = options.get("files") or []
        station_override: Optional[str] = options.get("station")
        do_commit: bool = bool(options.get("commit"))

        # Sammle Input-Dateien
        files: List[Path] = []
        if path_opt:
            p = Path(path_opt)
            if not p.is_dir():
                raise CommandError(f"--path ist kein Verzeichnis: {p}")
            files.extend(sorted(p.glob("hwlw-*.xml")))
        for f in files_cli:
            files.append(Path(f))

        if not files:
            raise CommandError("Keine XML-Dateien gefunden. Nutze --path oder übergib Dateinamen.")

        total_created = 0
        total_deleted = 0
        total_files = 0
        skipped = 0

        for xml_path in files:
            total_files += 1
            try:
                forecasts, station_found = parse_file(xml_path)
            except CommandError as e:
                self.stderr.write(self.style.ERROR(f"Fehler beim Parsen {xml_path.name}: {e}"))
                skipped += 1
                continue

            station = station_override or station_found
            if not station:
                self.stderr.write(self.style.WARNING(f"[SKIP] Station in {xml_path.name} nicht erkannt."))
                skipped += 1
                continue

            gauge = find_gauge_for_station(station)
            if not gauge:
                self.stderr.write(self.style.WARNING(f"[SKIP] Kein Gauge für Station '{station}' gefunden ({xml_path.name})."))
                skipped += 1
                continue

            self.stdout.write(f"{xml_path.name}: {len(forecasts)} Einträge für Station {station} → Gauge #{gauge.id} {gauge.name}")

            if do_commit:
                deleted, created = store_forecasts(gauge, forecasts)
                total_deleted += deleted
                total_created += created
                self.stdout.write(self.style.SUCCESS(
                    f"  gespeichert: created={created}, replaced={deleted} (Zeitfenster umspannt)."
                ))
            else:
                self.stdout.write(self.style.WARNING("  (Dry-Run: nichts geschrieben – mit --commit dauerhaft speichern)"))

        self.stdout.write("")
        self.stdout.write(self.style.MIGRATE_HEADING("Fertig"))
        self.stdout.write(f"  Dateien gelesen : {total_files}")
        self.stdout.write(f"  neu erstellt    : {total_created}")
        self.stdout.write(f"  ersetzt/gelöscht: {total_deleted}")
        self.stdout.write(f"  übersprungen    : {skipped}")