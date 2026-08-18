"""
store.py — Long-term store for past incidents, backed by Postgres.

Reads connection details from environment variables so the same code
works whether Postgres is running locally, in Docker, or via Airflow.
"""

import os
from datetime import datetime
import psycopg2

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")


def get_connection():
    return psycopg2.connect(
        host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
        user=DB_USER, password=DB_PASSWORD,
    )


def init_db():
    """Creates the incidents table if it doesn't exist yet. Safe to call every run."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id SERIAL PRIMARY KEY,
            date TIMESTAMP,
            incident_type TEXT,
            metrics TEXT,
            ai_root_cause TEXT,
            confirmed_correct TEXT,
            final_root_cause TEXT
        )
    """)
    conn.commit()
    cur.close()
    conn.close()


def save_incident(incident_type, metrics, ai_root_cause, confirmed_correct, final_root_cause):
    """Saves one closed incident to the store."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        """INSERT INTO incidents
           (date, incident_type, metrics, ai_root_cause, confirmed_correct, final_root_cause)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        (datetime.now(), incident_type, metrics,
         ai_root_cause, confirmed_correct, final_root_cause),
    )
    conn.commit()
    cur.close()
    conn.close()


def get_all_incidents():
    """Returns every stored incident, most recent first."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM incidents ORDER BY date DESC")
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


if __name__ == "__main__":
    # Quick way to check what's been saved so far:
    #   python store.py
    init_db()
    for row in get_all_incidents():
        print(row)
