from django.contrib import admin
from .models import (
    Region, Agency, Adapter, Water, Gauge,
    MeasurementParameter, Measurement, Forecast,
    AggregatedGaugeData, SignificantWaterLevel
)


@admin.register(Region)
class RegionAdmin(admin.ModelAdmin):
    list_display = ("code", "name")
    search_fields = ("code", "name")


@admin.register(Agency)
class AgencyAdmin(admin.ModelAdmin):
    list_display = ("name", "country")
    search_fields = ("name", "country")


@admin.register(Adapter)
class AdapterAdmin(admin.ModelAdmin):
    list_display = ("code", "description", "provides_forecasts", "provides_current")
    search_fields = ("code", "description")


@admin.register(Water)
class WaterAdmin(admin.ModelAdmin):
    list_display = ("name", "region")
    list_filter = ("region",)
    search_fields = ("name",)


@admin.register(Gauge)
class GaugeAdmin(admin.ModelAdmin):
    list_display = ("name", "water", "water_km", "adapter", "longitude", "latitude", "reference", "gauge_zero", "gauge_zero_unit", "gauge_zero_valid_from")
    list_filter = ("water__region", "adapter", "agency")
    search_fields = ("name", "adapter_key")

    actions = [
        "delete_bsh_gauges",
        "delete_danish_gauges",
        "delete_dutch_gauges",
        "delete_pegelonline_gauges"
    ]

    def delete_bsh_gauges(self, request, queryset):
        queryset.filter(adapter__code="bsh").delete()
    delete_bsh_gauges.short_description = "BSH-Gauges löschen"

    def delete_danish_gauges(self, request, queryset):
        queryset.filter(adapter__code="dmi").delete()
    delete_danish_gauges.short_description = "Dänische Pegel löschen"

    def delete_dutch_gauges(self, request, queryset):
        queryset.filter(adapter__code="getij").delete()
    delete_dutch_gauges.short_description = "Holländische Pegel löschen"

    def delete_pegelonline_gauges(self, request, queryset):
        queryset.filter(adapter__code="pegelonline").delete()
    delete_pegelonline_gauges.short_description = "Pegelonline-Pegel löschen"


@admin.register(MeasurementParameter)
class MeasurementParameterAdmin(admin.ModelAdmin):
    list_display = ("code", "unit", "description")
    search_fields = ("code", "description")


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    list_display = ("gauge", "parameter", "timestamp", "value", "unit", "trend")
    list_filter = ("parameter", "gauge__water__region")
    search_fields = ("gauge__name", "parameter__description")


@admin.register(Forecast)
class ForecastAdmin(admin.ModelAdmin):
    list_display = (
        'gauge',
        'get_water',
        'get_agency',
        'timestamp',
        'value',
        'tide_type'
    )
    list_filter = (
        'tide_type',
        'timestamp',
        'gauge__water',
        'gauge__agency',
    )
    search_fields = ("gauge__name",)

    @admin.display(ordering='gauge__water', description='Wasser')
    def get_water(self, obj):
        return obj.gauge.water.name if obj.gauge.water else "-"

    @admin.display(ordering='gauge__agency', description='Agentur')
    def get_agency(self, obj):
        return obj.gauge.agency.name if obj.gauge.agency else "-"


@admin.register(AggregatedGaugeData)
class AggregatedGaugeDataAdmin(admin.ModelAdmin):
    list_display = ("gauge", "date")
    list_filter = ("gauge__water__region",)
    search_fields = ("gauge__name",)


@admin.register(SignificantWaterLevel)
class SignificantWaterLevelAdmin(admin.ModelAdmin):
    list_display = ("gauge", "type", "value", "unit", "timespan_start", "timespan_end")
    list_filter = ("type", "gauge__water__region")
    search_fields = ("gauge__name",)