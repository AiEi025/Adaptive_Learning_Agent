import psycopg
import getpass
import json
from pathlib import Path
from datetime import date, datetime
from decimal import Decimal

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "adaptive_learning_agent",
    "user": "postgres",
    "password": getpass.getpass("PostgreSQL password: "),
}
def json_default(obj):
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, Decimal):
        return float(obj)
    return str(obj)

queries = {
    "assessments": """
        SELECT id, purpose, subject, topic, status, definition, created_at
        FROM assessments
    """,
    "assessment_attempts": """
        SELECT id, assessment_id, user_id, thread_id, status,
               answers, result, started_at, submitted_at
        FROM assessment_attempts
    """,
    "learning_events": """
        SELECT id, user_id, thread_id, subject, topic, kind,
               correct, difficulty, mastery_after, created_at
        FROM learning_events
        ORDER BY created_at DESC
    """,
    "chat_sessions": """
        SELECT thread_id, user_id, title, created_at, updated_at, deleted_at
        FROM chat_sessions
        ORDER BY created_at DESC
    """,
}

result = {}

with psycopg.connect(**DB_CONFIG) as conn:
    with conn.cursor() as cur:
        for table, query in queries.items():
            cur.execute(query)
            columns = [desc.name for desc in cur.description]
            rows = cur.fetchall()

            result[table] = [
                dict(zip(columns, row))
                for row in rows
            ]

            print(f"{table}: {len(rows)} records")

output = Path.home() / "Desktop" / "adapta_data_inspection.json"

output.write_text(
    json.dumps(result, ensure_ascii=False, indent=2, default=json_default),
    encoding="utf-8"
)

print(f"\nReport saved: {output}")
