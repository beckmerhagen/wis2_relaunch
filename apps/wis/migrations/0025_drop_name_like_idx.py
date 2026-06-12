# wis/migrations/0003_drop_name_like_idx.py
from django.db import migrations

SQL = """
DO $$
DECLARE idx text;
BEGIN
  SELECT indexname INTO idx
  FROM pg_indexes
  WHERE schemaname = current_schema()
    AND indexname = 'wis_gauge_name_d4c79eb3_like';  -- ggf. anpassen
  IF idx IS NOT NULL THEN
    EXECUTE 'DROP INDEX ' || quote_ident(idx);
  END IF;
END$$;
"""

class Migration(migrations.Migration):
    dependencies = [("wis", "0024_create_ci_collation")]
    operations = [migrations.RunSQL(SQL, migrations.RunSQL.noop)]