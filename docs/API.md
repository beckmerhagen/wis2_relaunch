# API Documentation

This document describes the REST API discovered from `config/urls.py`, `apps/api/urls.py`, `apps/api/v1/urls.py`, `apps/api/v2/urls.py`, viewsets, filters, and serializers.

The API is read-only. The active implementation is v2. v2 is mounted both under `/api/v2/` and directly under `/api/`.

## OpenAPI

`drf-spectacular` is configured in `REST_FRAMEWORK["DEFAULT_SCHEMA_CLASS"]` and in `config/urls.py`.

Generate and validate the schema:

```bash
python manage.py spectacular --file openapi.yaml --validate
```

Access generated documentation in a running server:

- Schema: `/api/schema/`
- Swagger UI: `/api/docs/`
- ReDoc: `/api/redoc/`

Schema generation was verified with zero errors. It produced warnings for `GaugeDetailSerializer.get_sig`, `get_m`, and `get_tf` because these computed fields do not have explicit schema type annotations.

## Common Response Field Conventions

Gauge serializers use compact field names:

| Field | Meaning |
| --- | --- |
| `id` | Gauge id |
| `n` | Gauge name |
| `lat` | Latitude rounded to 5 decimal places |
| `lon` | Longitude rounded to 5 decimal places |
| `wkm` | Water kilometer, if available |
| `w` | Water id |
| `r` | Region code |
| `ref` | Encoded reference system: `PNP=1`, `LAT=2`, `NAP=3`, `MSL=4`, `SKN=5` |
| `sig` | Significant water levels |
| `m` | Latest measurements |
| `tf` | Tide forecasts |

Computed fields with `None` values are removed from responses. Top-level field selection is supported with `?fields=id,n,lat,lon`.

Measurement unit codes in `m[].u`:

| Code | Unit |
| --- | --- |
| `0` | `mm` |
| `1` | `cm`, value transported as mm |
| `2` | `deg C * 10` |
| `3` | `m3/s` |
| `4` | `m`, value transported as mm |
| `5` | `m+NN`, value transported as mm |
| `6` | `m+PNP`, value transported as mm |
| `7` | seconds |
| `8` | `mm/h` |
| `9` | `m/s` |
| `10` | `m3` |
| `11` | `mS/cm` |
| `12` | `uS/cm` |
| `13` | `FNU` |
| `14` | percent |
| `15` | `mg/l` |

Tide forecast type codes in `tf[].k`:

| Code | Meaning |
| --- | --- |
| `0` | Low water (`LW`) |
| `1` | High water (`HW`) |

Trend codes in `m[].tr`:

| Code | Meaning |
| --- | --- |
| `-1` | Falling |
| `0` | Stable or unknown |
| `1` | Rising |

## Endpoints

### GET `/api/`

Description: API index that returns links to version roots and API documentation.

Parameters: none.

Response schema:

```json
{
  "versions": {
    "v1": "string",
    "v2": "string"
  },
  "schema": "string",
  "docs": "string",
  "redoc": "string"
}
```

Example request:

```bash
curl http://127.0.0.1:8000/api/
```

Example response:

```json
{
  "versions": {
    "v1": "http://127.0.0.1:8000/api/v1/",
    "v2": "http://127.0.0.1:8000/api/v2/"
  },
  "schema": "http://127.0.0.1:8000/api/schema/",
  "docs": "http://127.0.0.1:8000/api/docs/",
  "redoc": "http://127.0.0.1:8000/api/redoc/"
}
```

Known issue: the implementation reverses `v1:api-root`, but the v1 URL is named `v1-root`, so this endpoint may fail until the URL name is aligned.

### GET `/api/v1/`

Description: Placeholder for API v1.

Parameters: none.

Response schema:

```json
{
  "detail": "string"
}
```

Example request:

```bash
curl http://127.0.0.1:8000/api/v1/
```

Example response:

```json
{
  "detail": "v1 not implemented yet."
}
```

Status: `501 Not Implemented`.

### GET `/api/gauges/`

Alias of `GET /api/v2/gauges/`.

### GET `/api/v2/gauges/`

Description: List gauges with optional filtering, ordering, and compact field selection.

Parameters:

| Name | In | Type | Description |
| --- | --- | --- | --- |
| `q` | query | string | Free-text search across gauge name and water name |
| `water` | query | string | Water id or water name |
| `mode` | query | string | `level` for gauges with `water_km`, `tide` for gauges without `water_km` |
| `ordering` | query | string | One of `id`, `name`, `water_km`, with optional `-` prefix |
| `fields` | query | string | Comma-separated top-level fields to include |

Response schema:

```json
[
  {
    "id": 1,
    "n": "string",
    "lat": 53.12345,
    "lon": 8.12345,
    "wkm": 12.3,
    "w": 1,
    "r": "DE",
    "ref": 1
  }
]
```

Example request:

```bash
curl "http://127.0.0.1:8000/api/v2/gauges/?q=elbe&mode=level&ordering=water_km&fields=id,n,lat,lon,wkm"
```

Example response:

```json
[
  {
    "id": 42,
    "n": "HAMBURG ST. PAULI",
    "lat": 53.545,
    "lon": 9.96667,
    "wkm": 623.1
  }
]
```

### GET `/api/gauges/{id}/`

Alias of `GET /api/v2/gauges/{id}/`.

### GET `/api/v2/gauges/{id}/`

Description: Retrieve one gauge with significant levels, latest measurements, and tide forecasts in a time window.

Parameters:

| Name | In | Type | Description |
| --- | --- | --- | --- |
| `id` | path | integer | Gauge id |
| `hours` | query | integer | Forecast window from now, clamped to 12 through 336 hours. Takes precedence over `days` |
| `days` | query | integer | Forecast window from now, clamped to 1 through 14 days. Default: 6 |
| `fields` | query | string | Comma-separated top-level fields to include |

Response schema:

```json
{
  "id": 1,
  "n": "string",
  "lat": 53.12345,
  "lon": 8.12345,
  "wkm": 12.3,
  "w": 1,
  "r": "DE",
  "sig": [
    {
      "t": "MHW",
      "v": 2500
    }
  ],
  "m": [
    {
      "c": "W",
      "ts": 1762150800,
      "v": 6120,
      "u": 1,
      "tr": 1
    }
  ],
  "tf": [
    {
      "ts": 1762154400,
      "v": 6800,
      "k": 1
    }
  ],
  "ref": 1
}
```

Example request:

```bash
curl "http://127.0.0.1:8000/api/v2/gauges/42/?hours=48"
```

Example response:

```json
{
  "id": 42,
  "n": "HAMBURG ST. PAULI",
  "lat": 53.545,
  "lon": 9.96667,
  "wkm": 623.1,
  "w": 7,
  "r": "DE-NORD",
  "sig": [
    {
      "t": "MHW",
      "v": 2100
    }
  ],
  "m": [
    {
      "c": "W",
      "ts": 1762150800,
      "v": 6120,
      "u": 1,
      "tr": 0
    }
  ],
  "tf": [
    {
      "ts": 1762154400,
      "v": 6800,
      "k": 1
    },
    {
      "ts": 1762176000,
      "v": 1200,
      "k": 0
    }
  ],
  "ref": 1
}
```

Errors:

- `404` when the gauge does not exist.

### GET `/api/waters/`

Alias of `GET /api/v2/waters/`.

### GET `/api/v2/waters/`

Description: List waters with nested region data.

Parameters: none.

Response schema:

```json
[
  {
    "id": 1,
    "name": "string",
    "region": {
      "id": 1,
      "code": "string",
      "name": "string"
    }
  }
]
```

Example request:

```bash
curl http://127.0.0.1:8000/api/v2/waters/
```

Example response:

```json
[
  {
    "id": 7,
    "name": "Elbe",
    "region": {
      "id": 1,
      "code": "DE-NORD",
      "name": "Deutschland Nordsee"
    }
  }
]
```

### GET `/api/waters/{id}/`

Alias of `GET /api/v2/waters/{id}/`.

### GET `/api/v2/waters/{id}/`

Description: Retrieve one water with nested region data.

Parameters:

| Name | In | Type | Description |
| --- | --- | --- | --- |
| `id` | path | integer | Water id |

Response schema:

```json
{
  "id": 1,
  "name": "string",
  "region": {
    "id": 1,
    "code": "string",
    "name": "string"
  }
}
```

Example request:

```bash
curl http://127.0.0.1:8000/api/v2/waters/7/
```

Example response:

```json
{
  "id": 7,
  "name": "Elbe",
  "region": {
    "id": 1,
    "code": "DE-NORD",
    "name": "Deutschland Nordsee"
  }
}
```

Errors:

- `404` when the water does not exist.

### GET `/api/regions/`

Alias of `GET /api/v2/regions/`.

### GET `/api/v2/regions/`

Description: List regions.

Parameters: none.

Response schema:

```json
[
  {
    "id": 1,
    "code": "string",
    "name": "string"
  }
]
```

Example request:

```bash
curl http://127.0.0.1:8000/api/v2/regions/
```

Example response:

```json
[
  {
    "id": 1,
    "code": "DE-NORD",
    "name": "Deutschland Nordsee"
  },
  {
    "id": 2,
    "code": "NL",
    "name": "Niederlande"
  }
]
```

### GET `/api/regions/{id}/`

Alias of `GET /api/v2/regions/{id}/`.

### GET `/api/v2/regions/{id}/`

Description: Retrieve one region.

Parameters:

| Name | In | Type | Description |
| --- | --- | --- | --- |
| `id` | path | integer | Region id |

Response schema:

```json
{
  "id": 1,
  "code": "string",
  "name": "string"
}
```

Example request:

```bash
curl http://127.0.0.1:8000/api/v2/regions/1/
```

Example response:

```json
{
  "id": 1,
  "code": "DE-NORD",
  "name": "Deutschland Nordsee"
}
```

Errors:

- `404` when the region does not exist.

## Endpoint Summary

| URL | Method | Description |
| --- | --- | --- |
| `/api/` | GET | API index with version and documentation links |
| `/api/v1/` | GET | v1 placeholder, returns 501 |
| `/api/gauges/` | GET | Default v2 gauge list |
| `/api/gauges/{id}/` | GET | Default v2 gauge detail |
| `/api/waters/` | GET | Default v2 water list |
| `/api/waters/{id}/` | GET | Default v2 water detail |
| `/api/regions/` | GET | Default v2 region list |
| `/api/regions/{id}/` | GET | Default v2 region detail |
| `/api/v2/gauges/` | GET | v2 gauge list |
| `/api/v2/gauges/{id}/` | GET | v2 gauge detail |
| `/api/v2/waters/` | GET | v2 water list |
| `/api/v2/waters/{id}/` | GET | v2 water detail |
| `/api/v2/regions/` | GET | v2 region list |
| `/api/v2/regions/{id}/` | GET | v2 region detail |
| `/api/schema/` | GET | OpenAPI schema |
| `/api/docs/` | GET | Swagger UI |
| `/api/redoc/` | GET | ReDoc |
