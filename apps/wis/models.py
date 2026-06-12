
from django.db import models
from django.contrib.postgres.indexes import GinIndex


class Region(models.Model):
    code = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class Agency(models.Model):
    name = models.CharField(max_length=100, unique=True)
    country = models.CharField(max_length=50)

    def __str__(self):
        return f"{self.name} ({self.country})"


class Adapter(models.Model):
    code = models.CharField(max_length=20, unique=True)
    description = models.CharField(max_length=100)
    provides_forecasts = models.BooleanField(default=True)
    provides_current = models.BooleanField(default=True)

    def __str__(self):
        return self.code


class Water(models.Model):
    name = models.CharField(max_length=80, db_index=True)
    region = models.ForeignKey(Region, on_delete=models.PROTECT, related_name="waters")

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["name", "region"], name="unique_water_per_region")
        ]

    def __str__(self):
        return f"{self.name} ({self.region})"


class Gauge(models.Model):
    name = models.CharField(max_length=80, db_collation="ci_und")
    water = models.ForeignKey(Water, null=True, on_delete=models.CASCADE, related_name="gauges")
    adapter = models.ForeignKey(Adapter, on_delete=models.PROTECT)
    adapter_key = models.CharField(max_length=64, blank=True, null=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True)
    water_km = models.DecimalField(max_digits=7, decimal_places=2, null=True)
    agency = models.ForeignKey(Agency, on_delete=models.PROTECT)
    gauge_zero = models.FloatField(null=True, blank=True)
    gauge_zero_unit = models.CharField(max_length=50, null=True, blank=True)
    gauge_zero_valid_from = models.DateField(null=True, blank=True)
    reference = models.CharField(
        max_length=10,
        choices=[
            ("PNP", "Pegelnullpunkt"),
            ("NHN", "Normalhöhennull"),
            ("SKN", "Seekartennull"),
            ("LAT", "Lowest Astronomical Tide"),
            ("MSL", "Mean Sea Level"),
            ("NAP", "Normaal Amsterdams Peil"),
        ],
        null=True,
        blank=True,
        help_text="Bezugssystem für die Vorhersagewerte"
    )

    class Meta:
        ordering = ["name"]
        indexes = [
            # Trigram-Index (für LIKE/icontains-Suchen auf name)
            GinIndex(
                fields=["name"],
                name="gauge_name_trgm_idx",
                opclasses=["gin_trgm_ops"],
            ),
            models.Index(fields=["adapter_key"], name="gauge_adapter_key_idx"),
        ]

    def __str__(self):
        return self.name


class MeasurementParameter(models.Model):
    code = models.CharField(max_length=30, unique=True)
    unit = models.CharField(max_length=30)
    description = models.CharField(max_length=100)

    def __str__(self):
        return self.description


class Forecast(models.Model):
    gauge = models.ForeignKey(Gauge, on_delete=models.CASCADE, related_name="forecasts")
    timestamp = models.DateTimeField()
    value = models.IntegerField(null=True, blank=True, help_text="Tidenwert in cm")
    tide_type = models.CharField(
        max_length=2,
        choices=[("HW", "Hochwasser"), ("LW", "Niedrigwasser")],
        help_text="Typ der Gezeitenvorhersage"
    )

    class Meta:
        indexes = [models.Index(fields=["gauge", "timestamp"])]
        ordering = ["timestamp"]

    def __str__(self):
        return f"{self.get_tide_type_display()} bei {self.gauge.name} am {self.timestamp}"


class AggregatedGaugeData(models.Model):
    gauge = models.ForeignKey(Gauge, on_delete=models.CASCADE)
    date = models.DateField()
    json_data = models.JSONField()

    class Meta:
        unique_together = ("gauge", "date")
        indexes = [models.Index(fields=["gauge", "date"])]

    def __str__(self):
        return f"Aggregated data for {self.gauge} on {self.date}"



class Measurement(models.Model):
    gauge = models.ForeignKey(Gauge, on_delete=models.CASCADE)
    parameter = models.ForeignKey(MeasurementParameter, on_delete=models.CASCADE)
    timestamp = models.DateTimeField()
    value = models.FloatField()
    unit = models.CharField(max_length=30, null=True, blank=True)  # <--- NEU
    trend = models.CharField(
        max_length=10,
        choices=[("steigend", "Steigend"), ("fallend", "Fallend"), ("stabil", "Stabil")],
        null=True,
        blank=True,
    )

    class Meta:
        unique_together = ("gauge", "parameter", "timestamp")
        indexes = [models.Index(fields=["gauge", "timestamp"])]

    def __str__(self):
        return f"{self.gauge} – {self.parameter.code} – {self.timestamp}"


class SignificantWaterLevel(models.Model):
    from django.db import models

    class LevelType(models.TextChoices):
        GLW = "GlW", "Gleichwertiger Wasserstand"
        HSW = "HSW", "Höchster Schifffahrtswasserstand"
        MARK_I = "M_I", "Marke I"
        MARK_II = "M_II", "Marke II"

        MARK_III = "M_III", "Marke III"
        NSW = "NSW", "Niedrigster Schifffahrtswasserstand"
        PNP = "PNP", "Pegelnullpunkt"
        SKN = "SKN", "Seekartennull"
        RNW = "RNW", "Regulierungs-Niedrigwasser"
        ZS_I = "ZS_I", "Stauziel I"
        ZS_II = "ZS_II", "Stauziel II"
        TUGLW = "TuGLW", "Fahrrinnentiefe unter GlW"
        NNW = "NNW", "Niedrigster bekannter Wasserstand"
        HHW = "HHW", "Höchster bekannter Wasserstand"
        NW = "NW", "Niedrigster Wasserstand (Zeitraum)"
        HW = "HW", "Höchster Wasserstand (Zeitraum)"
        MNW = "MNW", "Mittlerer Niedrigwasserstand"
        MW = "MW", "Mittlerer Wasserstand"
        MHW = "MHW", "Mittlerer Hochwasserstand"
        CUSTOM = "CUSTOM", "Benutzerdefiniert"
        MThw = "MThw", "Mittleres Tidehochwasser"
        MTnw = "MTnw", "Mittleres Tideniedrigwasser"
        HThw = "HThw", "Höchstes Tidehochwasser"
        NTnw = "NTnw", "Niedrigstes Tideniedrigwasser"
        OBW = "OBW", "Oberer Bezugswasserstand"
        UBW = "UBW", "Unterer Bezugswasserstand"

        MHWI = "MHWI", "Mittleres Hochwasserintervall"
        MNWI = "MNWI", "Mittleres Niedrigwasserintervall"
        PNP_NHN = "PNP_NHN", "Pegelnullpunkt zu NHN"
        SKN_NHN = "SKN_NHN", "Seekartennull zu NHN"
        SKN_PNP = "SKN_PNP", "Seekartennull zu Pegelnullpunkt"
        LAT_MSL = "LAT_MSL", "LAT (niedrigster astronomischer Tidenstand) → MSL"
        MLWS_MSL = "MLWS_MSL", "MLWS (mittleres Springniedrigwasser) → MSL"
        Z0_MSL = "Z0_MSL", "Z₀ (Pegelnullpunkt) → MSL"


    gauge = models.ForeignKey("Gauge", on_delete=models.CASCADE, related_name="significant_levels")
    type = models.CharField(max_length=10, choices=LevelType.choices)
    value = models.FloatField()
    unit = models.CharField(max_length=10, default="cm")
    timespan_start = models.CharField(max_length=10, null=True)
    timespan_end = models.CharField(max_length=10, null=True)

    class Meta:
        unique_together = ("gauge", "type")

    def __str__(self):
        return f"{self.gauge.name} – {self.get_type_display()}: {self.value} {self.unit}"
    