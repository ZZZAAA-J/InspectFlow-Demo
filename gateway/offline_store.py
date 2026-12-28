import sqlite3
from pathlib import Path

import json
from contextlib import closing

DB_PATH = Path(__file__).resolve().parent / "offline.db"


def init_db():
    with closing(sqlite3.connect(DB_PATH)) as conn:
        with conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS pending_records (
                    event_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS failed_records (
                    event_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    failed_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)

def save_record(data):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        with conn:
            conn.execute("""
                INSERT INTO pending_records (event_id, payload)
                VALUES (?, ?)
                ON CONFLICT(event_id) DO NOTHING
            """, (
                data["eventId"],
                json.dumps(data, ensure_ascii=False)
            ))

def get_records(limit=10):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        cursor = conn.execute("""
            SELECT payload
            FROM pending_records
            ORDER BY created_at ASC, rowid ASC
            LIMIT ?
        """, (limit,))

        rows = cursor.fetchall()

        return [json.loads(row[0]) for row in rows]

def delete_record(event_id):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        with conn:
            conn.execute("""
                DELETE FROM pending_records WHERE event_id = ?
            """, (event_id,))

def move_to_failed(data, reason):
    with closing(sqlite3.connect(DB_PATH)) as conn:
        with conn:
            conn.execute("""
                INSERT INTO failed_records
                (event_id, payload, reason)
                VALUES (?, ?, ?)
            """, (
                data["eventId"],
                json.dumps(data, ensure_ascii=False),
                reason
            ))

            conn.execute("""
                DELETE FROM pending_records
                WHERE event_id = ?
            """, (data["eventId"],))

def get_record_counts():

    with closing(sqlite3.connect(DB_PATH)) as conn:

        cursor = conn.execute("""
            SELECT
                (SELECT COUNT(*) FROM pending_records),
                (SELECT COUNT(*) FROM failed_records)
        """)

        row = cursor.fetchone()

        return row[0], row[1]
