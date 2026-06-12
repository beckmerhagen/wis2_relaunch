from django.utils import timezone

def compute_tide_status(gauge):
    now = timezone.now()

    next_forecast = gauge.forecasts.filter(timestamp__gte=now).order_by("timestamp").first()
    if not next_forecast:
        return None

#    phase_code = "HW" if next_forecast.trend == "high" else "LW"

    return {
        "timestamp": next_forecast.timestamp,
        "value": next_forecast.value,
        "tide_type": next_forecast.tide_type
    }