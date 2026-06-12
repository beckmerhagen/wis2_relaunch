# wis/migrations/0002_ci_collation.py
from django.db import migrations
from django.contrib.postgres.operations import CreateCollation

class Migration(migrations.Migration):
    dependencies = [
        ("wis", "0023_alter_significantwaterlevel_type"),  # ← auf deine erste/letzte bestehende Migration verweisen
    ]
    operations = [
        # ICU Collation: case-insensitive, nondeterministic
        CreateCollation(
            name="ci_und",
            provider="icu",
            locale="und-u-ks-level2",
            deterministic=False,
        ),
    ]