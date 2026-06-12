# wis/migrations/0026a_enable_pg_trgm.py
from django.db import migrations
from django.contrib.postgres.operations import TrigramExtension

class Migration(migrations.Migration):
    dependencies = [
        ("wis", "0025_drop_name_like_idx"),   # NACH 0025, VOR deinem 0026-Index
    ]
    operations = [
        TrigramExtension(),
    ]