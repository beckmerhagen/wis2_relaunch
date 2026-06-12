# WIS2 Backend Service

This repository contains the backend service of WIS2. The frontend client is maintained separately.

WIS2 Backend Service is a Django and Django REST Framework project for collecting, normalizing, storing, and serving water gauge metadata, current measurements, significant water levels, and tide forecasts from public data providers.

## Overview

The backend imports cross-border water and tide data from Pegelonline, BSH, DMI, and Rijkswaterstaat-style Dutch sources. It stores the normalized data in PostgreSQL, exposes read-only REST endpoints, generates OpenAPI documentation with `drf-spectacular`, and supports scheduled background imports through Celery, Redis, and `django-celery-beat`.

## Features

- Backend-only Django service.
- Read-only REST API for gauges, waters, and regions.
- API version routing under `/api/v1/` and `/api/v2/`.
- Default v2 API mounted directly under `/api/`.
- Compact gauge payloads for API consumers.
- Gauge filtering by free text, water, and mode.
- Gauge detail responses with latest measurements, significant water levels, and future tide forecasts.
- PostgreSQL-backed domain model with ICU collation and trigram search support.
- Management commands for Pegelonline, BSH, DMI, and Dutch XML imports.
- Celery task for Pegelonline imports.
- `django-celery-beat` support for database-backed periodic schedules.
- OpenAPI schema, Swagger UI, and ReDoc via `drf-spectacular`.
- Django admin for domain models and periodic task management.
- Production deployment path with Gunicorn, Nginx, Redis, PostgreSQL, Celery, and systemd.

## Architecture

```mermaid
flowchart TD
    subgraph Sources["External data providers"]
        Pegelonline["Pegelonline REST API"]
        BSH["BSH tide text files"]
        DMI["DMI tide text files"]
        RWS["Rijkswaterstaat / Dutch XML files"]
    end

    subgraph Django["Django backend"]
        Commands["Management commands"]
        Tasks["Celery tasks"]
        API["Django REST Framework API"]
        Schema["drf-spectacular OpenAPI"]
        Admin["Django admin"]
        Models["apps.wis domain models"]
    end

    subgraph Services["Infrastructure services"]
        Postgres["PostgreSQL"]
        Redis["Redis"]
        Beat["django-celery-beat"]
        Worker["Celery worker"]
    end

    subgraph Runtime["Production runtime"]
        Nginx["Nginx reverse proxy"]
        Gunicorn["Gunicorn WSGI"]
        Systemd["systemd services"]
    end

    Pegelonline --> Commands
    BSH --> Commands
    DMI --> Commands
    RWS --> Commands
    Beat --> Worker
    Worker --> Tasks
    Tasks --> Commands
    Worker <--> Redis
    Commands --> Models
    API --> Models
    Admin --> Models
    Schema --> API
    Models <--> Postgres
    Nginx --> Gunicorn
    Gunicorn --> API
    Systemd --> Gunicorn
    Systemd --> Worker
    Systemd --> Beat
```

## Technology Stack

- Python 3.11
- Django 5.2.4
- Django REST Framework 3.16
- drf-spectacular 0.28
- PostgreSQL via `psycopg2-binary` and `dj-database-url`
- Redis as Celery broker and result backend
- Celery 5.5
- django-celery-beat
- django-filter
- django-cors-headers
- Gunicorn
- Nginx
- systemd for production process management

`requirements.txt` also contains `mysqlclient`, but the active settings use `DATABASE_URL` and the migrations rely on PostgreSQL features.

## Repository Structure

```text
.
+-- apps/
|   +-- api/                 # API index and versioned routing
|   |   +-- v1/              # v1 placeholder endpoint
|   |   +-- v2/              # active DRF viewsets and serializers
|   +-- wis/                 # Water information domain app
|       +-- management/      # Import management commands
|       +-- migrations/      # Database schema migrations
|       +-- admin.py         # Django admin registrations
|       +-- filters.py       # DRF/django-filter filters
|       +-- models.py        # Domain model
|       +-- serializers.py   # Legacy app-level serializers
|       +-- tasks.py         # Celery tasks
|       +-- views.py         # Legacy app-level viewsets
+-- config/
|   +-- settings/            # base/dev/prod settings
|   +-- asgi.py
|   +-- celery_app.py
|   +-- urls.py
|   +-- wsgi.py
+-- docs/
|   +-- API.md
|   +-- DEPLOYMENT.md
|   +-- IMPORTS.md
+-- manage.py
+-- requirements.txt
```

Generated and local-only artifacts such as `venv/`, `staticfiles/`, `__pycache__/`, `.DS_Store`, `.env`, `celerybeat-schedule.db`, and logs should not be published to GitHub.

## Django Project Structure

### `config`

- `config/settings/base.py`: Installed apps, middleware, templates, `DATABASE_URL`, REST framework defaults, OpenAPI settings, static files, and Celery defaults.
- `config/settings/dev.py`: Development settings. `manage.py` defaults to this module.
- `config/settings/prod.py`: Production settings. `config/wsgi.py` defaults to this module.
- `config/urls.py`: Admin, `/api/`, OpenAPI schema, Swagger UI, and ReDoc routes.
- `config/celery_app.py`: Celery application configured from Django settings and auto-discovered tasks.
- `config/wsgi.py`: WSGI entrypoint for Gunicorn.
- `config/asgi.py`: ASGI entrypoint.

### `apps.wis`

Core domain app for water information:

- Models for regions, agencies, adapters, waters, gauges, measurements, forecasts, aggregated data, and significant water levels.
- Admin registrations and admin bulk actions.
- Gauge filters.
- Celery task definitions.
- Import management commands.
- PostgreSQL-specific migrations for collation and trigram search.

### `apps.api`

API routing app:

- `/api/`: JSON API index.
- `/api/v1/`: placeholder endpoint returning HTTP 501.
- `/api/v2/`: active API implemented with DRF viewsets.
- `/api/` also includes v2 routes directly, so `/api/gauges/`, `/api/waters/`, and `/api/regions/` are v2 aliases.

## Database Design Overview

```mermaid
erDiagram
    REGION ||--o{ WATER : contains
    WATER ||--o{ GAUGE : has
    AGENCY ||--o{ GAUGE : operates
    ADAPTER ||--o{ GAUGE : imports
    GAUGE ||--o{ MEASUREMENT : has
    MEASUREMENT_PARAMETER ||--o{ MEASUREMENT : classifies
    GAUGE ||--o{ FORECAST : has
    GAUGE ||--o{ SIGNIFICANT_WATER_LEVEL : has
    GAUGE ||--o{ AGGREGATED_GAUGE_DATA : has

    REGION {
        bigint id
        string code
        string name
    }
    WATER {
        bigint id
        string name
        bigint region_id
    }
    AGENCY {
        bigint id
        string name
        string country
    }
    ADAPTER {
        bigint id
        string code
        string description
        boolean provides_forecasts
        boolean provides_current
    }
    GAUGE {
        bigint id
        string name
        string adapter_key
        decimal longitude
        decimal latitude
        decimal water_km
        float gauge_zero
        string gauge_zero_unit
        date gauge_zero_valid_from
        string reference
    }
    MEASUREMENT_PARAMETER {
        bigint id
        string code
        string unit
        string description
    }
    MEASUREMENT {
        bigint id
        datetime timestamp
        float value
        string unit
        string trend
    }
    FORECAST {
        bigint id
        datetime timestamp
        integer value
        string tide_type
    }
    SIGNIFICANT_WATER_LEVEL {
        bigint id
        string type
        float value
        string unit
        string timespan_start
        string timespan_end
    }
    AGGREGATED_GAUGE_DATA {
        bigint id
        date date
        json json_data
    }
```

PostgreSQL-specific details:

- `DATABASE_URL` is required.
- `Gauge.name` uses the `ci_und` ICU collation.
- Migrations create the `ci_und` collation.
- Migrations enable `pg_trgm`.
- `Gauge.name` has a trigram GIN index named `gauge_name_trgm_idx`.
- `Gauge.adapter_key` has an index named `gauge_adapter_key_idx`.
- `Measurement` is unique by `(gauge, parameter, timestamp)`.
- `AggregatedGaugeData` is unique by `(gauge, date)`.
- `SignificantWaterLevel` is unique by `(gauge, type)`.

## API Overview

The public API is read-only.

- API index: `/api/`
- v1 placeholder: `/api/v1/`
- v2 gauges: `/api/v2/gauges/`
- v2 waters: `/api/v2/waters/`
- v2 regions: `/api/v2/regions/`
- Default v2 aliases: `/api/gauges/`, `/api/waters/`, `/api/regions/`
- OpenAPI schema: `/api/schema/`
- Swagger UI: `/api/docs/`
- ReDoc: `/api/redoc/`

Detailed API documentation is in [docs/API.md](docs/API.md).

## OpenAPI / drf-spectacular

`drf-spectacular` is configured as the default DRF schema class:

```python
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}
```

Generate and validate the OpenAPI schema:

```bash
python manage.py spectacular --file openapi.yaml --validate
```

Access documentation in a running backend:

- Schema: `http://127.0.0.1:8000/api/schema/`
- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- ReDoc: `http://127.0.0.1:8000/api/redoc/`

Schema generation was verified with zero errors. It currently emits warnings for `GaugeDetailSerializer.get_sig`, `get_m`, and `get_tf` because those computed fields do not have explicit OpenAPI type annotations.

## Data Import Pipelines

The backend imports data through Django management commands.

| Provider | Command | Data type |
| --- | --- | --- |
| Pegelonline / WSV | `python manage.py import_pegelonline` | Gauges, waters, agencies, current measurements, gauge zero, characteristic levels |
| BSH | `python manage.py import_bsh --path <dir>` | German tide gauges, tide forecasts, reference/significant levels |
| DMI | `python manage.py import_dk --path <dir>` | Danish/Faroe tide forecasts and reference levels |
| Rijkswaterstaat / Dutch HWLW | `python manage.py import_nl --path <dir> --commit` | Dutch high/low water forecasts for existing gauges |

See [docs/IMPORTS.md](docs/IMPORTS.md) for detailed command behavior, inputs, and scheduling.

## Background Jobs

`apps.wis.tasks.import_pegelonline_task` wraps `call_command("import_pegelonline")` as a Celery task.

Task behavior:

- Auto-retries exceptions.
- Uses retry backoff.
- Allows up to five retries.
- Has a 60 second time limit.

`django-celery-beat` is installed and configured with `django_celery_beat.schedulers:DatabaseScheduler`, so periodic import schedules can be managed in Django admin.

## Local Development Setup

Create and activate a virtual environment:

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Create `.env` next to `manage.py`:

```env
DEBUG=True
SECRET_KEY=replace-me
ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgres://wis2:wis2_password@127.0.0.1:5432/wis2
```

Apply migrations and start the backend:

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```

Useful local URLs:

- Admin: `http://127.0.0.1:8000/admin/`
- API: `http://127.0.0.1:8000/api/`
- Swagger UI: `http://127.0.0.1:8000/api/docs/`
- ReDoc: `http://127.0.0.1:8000/api/redoc/`

## PostgreSQL Setup

```bash
sudo apt update
sudo apt install postgresql postgresql-contrib
sudo -u postgres psql
```

```sql
CREATE DATABASE wis2;
CREATE USER wis2 WITH PASSWORD 'wis2_password';
ALTER ROLE wis2 SET client_encoding TO 'utf8';
ALTER ROLE wis2 SET default_transaction_isolation TO 'read committed';
ALTER ROLE wis2 SET timezone TO 'Europe/Berlin';
GRANT ALL PRIVILEGES ON DATABASE wis2 TO wis2;
\c wis2
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

PostgreSQL must support ICU collations for the `ci_und` migration to succeed.

## Redis and Celery

Install and verify Redis:

```bash
sudo apt install redis-server
sudo systemctl enable --now redis-server
redis-cli ping
```

Start a worker:

```bash
celery -A config.celery_app worker -l info
```

Start Celery Beat:

```bash
celery -A config.celery_app beat -l info
```

Default Redis URLs:

- Broker: `redis://localhost:6379/0`
- Result backend: `redis://localhost:6379/1`

## Deployment

Production deployment is documented in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

The intended production layout is:

- PostgreSQL database.
- Redis service.
- Gunicorn serving `config.wsgi:application`.
- Nginx as reverse proxy and static file server.
- systemd services for Gunicorn, Celery worker, and Celery Beat.
- Let's Encrypt certificates via Certbot.

## Environment Variables

| Variable | Required | Example | Purpose |
| --- | --- | --- | --- |
| `DEBUG` | Yes | `False` | Enables/disables Django debug mode |
| `SECRET_KEY` | Yes | `change-me` | Django signing key |
| `ALLOWED_HOSTS` | Yes | `example.com,www.example.com` | Comma-separated host list |
| `DATABASE_URL` | Yes | `postgres://user:pass@127.0.0.1:5432/wis2` | Database connection |

Redis URLs are currently defined in Django settings rather than environment variables.

## Common Troubleshooting

### `DATABASE_URL` is missing

`config/settings/base.py` calls `env.db("DATABASE_URL")`, so Django startup requires this variable.

### PostgreSQL collation migration fails

Use a PostgreSQL build with ICU support. The project creates and uses an ICU collation named `ci_und`.

### Trigram migration fails

Ensure `postgresql-contrib` is installed and `pg_trgm` can be created:

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

### `/api/` index raises a reverse URL error

`apps/api/views.py` reverses `v1:api-root`, while `apps/api/v1/urls.py` currently names the v1 root `v1-root`. The v2 endpoints and direct API routes are unaffected.

### OpenAPI schema warnings for `sig`, `m`, and `tf`

Schema generation succeeds, but these computed fields are typed generically because the serializer methods lack explicit schema annotations.

### Celery cannot connect to Redis

Confirm Redis is running:

```bash
redis-cli ping
```

Expected response:

```text
PONG
```

## Publish Checklist

Before publishing to GitHub:

- Add a `.gitignore`.
- Exclude `.env`.
- Exclude `venv/`.
- Exclude `staticfiles/`.
- Exclude `__pycache__/`.
- Exclude `.DS_Store`.
- Exclude local Celery Beat database files such as `celerybeat-schedule.db`.
- Exclude logs such as `error.log`.
- Exclude database dumps, private keys, certificates, and local media files.

## Roadmap

- Add a production-ready `.gitignore`.
- Add committed deployment templates for systemd, Gunicorn, Nginx, and Celery.
- Move Redis connection URLs to environment variables.
- Add tests for import commands, filtering, serializers, and schema generation.
- Add explicit OpenAPI annotations for compact computed serializer fields.
- Review and remove legacy or experimental import command files.
- Add a repeatable database seed/import workflow for new environments.
