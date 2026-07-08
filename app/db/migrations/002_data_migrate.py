"""Import CSV exports into PostgreSQL.

Usage:
    python app/db/migrations/002_data_migrate.py --csv-dir ./exports

CSV files should be named after tables, for example users.csv and messages.csv.
The script loads tables in dependency order and resets identity sequences.
"""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path

import psycopg2
from psycopg2.extras import Json


TABLES = [
    "users",
    "personas",
    "chat_sessions",
    "messages",
    "favorites",
    "memory_events",
    "active_messages",
    "app_versions",
    "user_agreements",
    "complaint_reports",
]

JSON_COLUMNS = {
    "personas": {"persona_data"},
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--csv-dir", required=True)
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    args = parser.parse_args()
    if not args.database_url:
        raise SystemExit("DATABASE_URL is required")

    csv_dir = Path(args.csv_dir)
    with psycopg2.connect(args.database_url.replace("+psycopg2", "")) as conn:
        with conn.cursor() as cur:
            for table in TABLES:
                path = csv_dir / f"{table}.csv"
                if not path.exists():
                    continue
                with path.open("r", encoding="utf-8-sig", newline="") as fh:
                    reader = csv.DictReader(fh)
                    rows = list(reader)
                if not rows:
                    continue
                columns = reader.fieldnames or []
                placeholders = ", ".join(["%s"] * len(columns))
                column_sql = ", ".join(columns)
                sql = f"INSERT INTO {table} ({column_sql}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
                for row in rows:
                    values = []
                    for column in columns:
                        value = row[column] if row[column] != "" else None
                        if value is not None and column in JSON_COLUMNS.get(table, set()):
                            value = Json(value)
                        values.append(value)
                    cur.execute(sql, values)
                cur.execute(
                    """
                    SELECT setval(
                        pg_get_serial_sequence(%s, 'id'),
                        COALESCE((SELECT MAX(id) FROM """ + table + """), 1),
                        true
                    )
                    """,
                    (table,),
                )
                print(f"imported {table}: {len(rows)} rows")


if __name__ == "__main__":
    main()
