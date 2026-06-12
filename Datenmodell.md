```mermaid

classDiagram
    class Region {
        +String code
        +String name
    }

    class Agency {
        +String name
        +String country
    }

    class Adapter {
        +String code
        +String description
        +Boolean provides_forecasts
        +Boolean provides_current
    }

    class Water {
        +String name
        +Region region
    }

    class Gauge {
        +String name
        +Water water
        +Adapter adapter
        +String adapter_key
        +Decimal longitude
        +Decimal latitude
        +Decimal water_km
        +Agency agency
    }

    class MeasurementParameter {
        +String code
        +String unit
        +String description
    }

    class Measurement {
        +Gauge gauge
        +MeasurementParameter parameter
        +DateTime timestamp
        +Float value
    }

    class Forecast {
        +Gauge gauge
        +MeasurementParameter parameter
        +DateTime timestamp
        +Float value
        +String source
        +String trend
    }

    class AggregatedGaugeData {
        +Gauge gauge
        +Date date
        +JSON json_data
    }

    class SignificantWaterLevel {
        +Gauge gauge
        +Enum type
        +Float value
        +String unit
        +String timespan_start
        +String timespan_end
    }

    %% Beziehungen
    Water --> Region
    Gauge --> Water
    Gauge --> Adapter
    Gauge --> Agency
    Measurement --> Gauge
    Measurement --> MeasurementParameter
    Forecast --> Gauge
    Forecast --> MeasurementParameter
    AggregatedGaugeData --> Gauge
    SignificantWaterLevel --> Gauge