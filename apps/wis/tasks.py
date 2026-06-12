# apps/wis/tasks.py

from celery import shared_task
from django.core.management import call_command
import logging

logger = logging.getLogger(__name__)

@shared_task(
    bind=True,
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=5,
    time_limit=60,
)
def import_pegelonline_task(self):
    logger.info("Starte Import Pegelonline…")
    call_command("import_pegelonline")
    logger.info("Import Pegelonline abgeschlossen.")