# apps/wis/apps.py

from django.apps import AppConfig

class WisConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    # Vollqualifizierter Modulpfad der App:
    name = 'apps.wis'  # App-Label bleibt "wis"