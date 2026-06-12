# Data Import Pipelines

This document describes the backend import commands, external data providers, stored data, and scheduling model.

All commands are Django management commands and should be run from the repository root with the correct settings module and virtual environment activated.

## Import Architecture

```mermaid
flowchart TD
    Pegelonline["Pegelonline REST API"] --> ImportPegel["import_pegelonline"]
    BSH["BSH text files"] --> ImportBSH["import_bsh"]
    DMI["DMI text files"] --> ImportDK["import_dk"]
    RWS["Rijkswaterstaat / Dutch XML files"] --> ImportNL["import_nl"]

    ImportPegel --> Models["apps.wis models"]
    ImportBSH --> Models
    ImportDK --> Models
    ImportNL --> Models

    Models --> Postgres["PostgreSQL"]

    Beat["django-celery-beat"] --> Worker["Celery worker"]
    Worker --> Task["import_pegelonline_task"]
    Task --> ImportPegel
    Worker <--> Redis["Redis"]
```

## Provider Summary

| Provider | Command | Input | Main models touched |
| --- | --- | --- | --- |
| Pegelonline / WSV | `import_pegelonline` | Live JSON API | `Adapter`, `Agency`, `Region`, `Water`, `Gauge`, `MeasurementParameter`, `Measurement`, `SignificantWaterLevel` |
| BSH | `import_bsh --path <dir>` | Local `.txt` files | `Region`, `Water`, `Agency`, `Adapter`, `Gauge`, `Forecast`, `SignificantWaterLevel` |
| DMI | `import_dk --path <dir>` | Local `.txt` files | `Region`, `Water`, `Agency`, `Adapter`, `Gauge`, `Forecast`, `SignificantWaterLevel` |
| Rijkswaterstaat / Dutch HWLW | `import_nl --path <dir> --commit` | Local `hwlw-*.xml` files | `Gauge`, `Forecast` |

## Pegelonline Import

Command:

```bash
python manage.py import_pegelonline
```

Source:

```text
https://www.pegelonline.wsv.de/webservices/rest-api/v2/stations.json?includeTimeseries=true&includeCurrentMeasurement=true&includeCharacteristicValues=true
```

Behavior:

- Imports stations that have a water level time series with shortname `W`.
- Creates or reuses the `pegelonline` adapter.
- Creates a Germany region record.
- Creates waters from Pegelonline water metadata.
- Creates agencies from station metadata.
- Creates gauges using the station UUID as `adapter_key`.
- Stores coordinates, water kilometer, gauge zero value, gauge zero unit, and gauge zero valid-from date.
- Creates measurement parameters for time series.
- Stores current measurements with timestamp, value, unit, and calculated trend.
- Stores characteristic values as `SignificantWaterLevel` records.

Scheduling:

`apps.wis.tasks.import_pegelonline_task` wraps this command as a Celery task.

## BSH Import

Command:

```bash
python manage.py import_bsh --path /path/to/bsh_txt_files
```

Input:

- Directory containing BSH `.txt` files.
- Files are read using `latin-1` encoding.

Behavior:

- Creates region `DE-NORD` with name `Deutschland Nordsee`.
- Creates default water `Nordsee`.
- Creates agency `BSH`.
- Creates adapter `bsh`.
- Parses station name, adapter key, reference system, and coordinates from file headers.
- Stores forecast rows as `Forecast` records.
- Maps tide types to `HW` and `LW`.
- Stores BSH reference/significant levels:
  - `PNP_NHN`
  - `SKN_NHN`
  - `SKN_PNP`
  - `MHW`
  - `MNW`
  - `MHWI`
  - `MNWI`

Notes:

- Timestamps are converted to UTC.
- Forecast values are stored in centimeters.
- Some BSH files may use different reference systems such as `PNP` or `SKN`; the command stores the detected gauge reference when it matches model choices.

## DMI Import

Command:

```bash
python manage.py import_dk --path /path/to/dmi_txt_files
```

Input:

- Directory containing DMI `.txt` files.
- Metadata is parsed from comment/header lines.

Behavior:

- Creates region `DK-FAROE` with name `Faeroeer/Daenemark`.
- Creates default water `Nordatlantik`.
- Creates agency `DMI`.
- Creates adapter `dmi`.
- Extracts coordinates from metadata.
- Resolves timezone offsets from metadata.
- Parses forecast values and converts timestamps to UTC.
- Alternates inferred tide types between `HW` and `LW`.
- Stores reference levels:
  - `LAT_MSL`
  - `MLWS_MSL`
  - `Z0_MSL`

Notes:

- `parse_reference_system` can return values such as `HAT`, `Z0`, or `UNKNOWN`, but the `Gauge.reference` model choices currently only include `PNP`, `NHN`, `SKN`, `LAT`, `MSL`, and `NAP`. Review this before importing DMI files with references outside the model choices.

## Rijkswaterstaat / Dutch Import

Command:

```bash
python manage.py import_nl --path /path/to/nl_xml_files
python manage.py import_nl --path /path/to/nl_xml_files --commit
```

Input:

- Directory containing files named like `hwlw-<station>-<start>-<end>.xml`.
- Optional positional XML files can also be passed.
- Optional `--station <code>` overrides station detection from the filename.

Behavior:

- Parses XML files into forecast objects.
- Extracts station code from filename unless `--station` is provided.
- Looks up an existing `Gauge` by `adapter_key`.
- Skips files if no matching gauge exists.
- Parses timestamps as UTC-aware datetimes.
- Allows missing forecast values and stores them as `NULL`.
- Infers tide type from XML tag or attributes when possible.
- Deletes existing forecasts in the covered time range with a one-day buffer before inserting replacements.

Important:

- The command is dry-run by default.
- Data is written only when `--commit` is passed.

Examples:

```bash
python manage.py import_nl --path /srv/wis2/imports/nl
python manage.py import_nl --path /srv/wis2/imports/nl --commit
python manage.py import_nl /srv/wis2/imports/nl/hwlw-ABC-20250101-20251231.xml --station ABC --commit
```

## Legacy or Experimental Import Files

The command directory also contains files named:

- `import_nl_alt.py`
- `import_nl NEU.py`

These appear to be legacy or experimental implementations. Review them before use. The active Django command name `import_nl` is provided by `apps/wis/management/commands/import_nl.py`.

## Celery Task

Task:

```text
apps.wis.tasks.import_pegelonline_task
```

Implementation:

- Calls `call_command("import_pegelonline")`.
- Retries exceptions with backoff.
- Maximum retries: `5`.
- Time limit: `60` seconds.

Run a worker:

```bash
celery -A config.celery_app worker -l info
```

Run Beat:

```bash
celery -A config.celery_app beat -l info
```

## Scheduling with django-celery-beat

The project is configured with:

```python
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
```

To schedule the Pegelonline import:

1. Run migrations.
2. Create a Django superuser.
3. Start Redis.
4. Start a Celery worker.
5. Start Celery Beat.
6. Open Django admin.
7. Add an interval or crontab schedule.
8. Add a periodic task with task name `apps.wis.tasks.import_pegelonline_task`.

## Recommended Production Import Directories

```text
/srv/wis2/imports/bsh
/srv/wis2/imports/dmi
/srv/wis2/imports/nl
```

Create them:

```bash
sudo mkdir -p /srv/wis2/imports/bsh /srv/wis2/imports/dmi /srv/wis2/imports/nl
sudo chown -R wis2:wis2 /srv/wis2/imports
```

## Operational Checks

Check recent import data in Django shell:

```bash
python manage.py shell
```

```python
from apps.wis.models import Gauge, Measurement, Forecast
Gauge.objects.count()
Measurement.objects.order_by("-timestamp").first()
Forecast.objects.order_by("-timestamp").first()
```

Check Celery logs when running under systemd:

```bash
sudo journalctl -u wis2-celery -f
sudo journalctl -u wis2-celerybeat -f
```

## Troubleshooting

### Pegelonline import fails with network errors

Confirm the server can reach `www.pegelonline.wsv.de` and that outbound HTTPS is allowed.

### BSH or DMI command reports invalid path

Pass an existing directory with provider files:

```bash
python manage.py import_bsh --path /absolute/path/to/files
```

### Dutch import writes no data

Check:

- File names match `hwlw-*.xml`.
- The station code is present in the filename or passed with `--station`.
- A `Gauge` exists with matching `adapter_key`.
- `--commit` is passed.

### Celery scheduled import does not run

Check:

- Redis is running.
- Celery worker is running.
- Celery Beat is running.
- The periodic task exists in Django admin.
- The task name is exactly `apps.wis.tasks.import_pegelonline_task`.
