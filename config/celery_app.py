# config/celery_app.py

import os
from celery import Celery
from django.conf import settings

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("config")
app.config_from_object("django.conf:settings", namespace="CELERY")
# Wichtig: Autodiscover auf INSTALLED_APPS, damit apps.wis.tasks gefunden wird
app.autodiscover_tasks(lambda: settings.INSTALLED_APPS)