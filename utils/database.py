import sqlite3
from datetime import datetime

DEFAULT_DB_PATH = "restaurant.db"


def get_connection(db_path=DEFAULT_DB_PATH):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path=DEFAULT_DB_PATH):
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        # Auto-migrate if older column structure exists
        cursor.execute("PRAGMA table_info(snapshots)")
        snap_cols = [r[1] for r in cursor.fetchall()]
        if snap_cols and "guests" not in snap_cols:
            conn.execute("DROP TABLE IF EXISTS snapshots")

        cursor.execute("PRAGMA table_info(visits)")
        visit_cols = [r[1] for r in cursor.fetchall()]
        if visit_cols and "seconds" not in visit_cols:
            conn.execute("DROP TABLE IF EXISTS visits")

        # Image 4 schema: snapshots recorded every 5 seconds
        conn.execute("""
            CREATE TABLE IF NOT EXISTS snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
                occupied_tables INTEGER NOT NULL,
                guests INTEGER NOT NULL
            )
        """)

        # Image 4 schema: visits recorded when table is free again
        conn.execute("""
            CREATE TABLE IF NOT EXISTS visits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                table_name TEXT NOT NULL,
                started TEXT NOT NULL,
                ended TEXT NOT NULL,
                seconds INTEGER NOT NULL,
                guests INTEGER NOT NULL
            )
        """)
        conn.commit()
    finally:
        conn.close()


def record_snapshot(occupied_tables, guests, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute("""
            INSERT INTO snapshots (timestamp, occupied_tables, guests)
            VALUES (?, ?, ?)
        """, (now_str, int(occupied_tables), int(guests)))
        conn.commit()
    finally:
        conn.close()


def record_visit(table_name, started, ended, seconds, guests, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        started_str = started.strftime("%Y-%m-%d %H:%M:%S") if isinstance(started, datetime) else str(started)
        ended_str = ended.strftime("%Y-%m-%d %H:%M:%S") if isinstance(ended, datetime) else str(ended)
        conn.execute("""
            INSERT INTO visits (table_name, started, ended, seconds, guests)
            VALUES (?, ?, ?, ?, ?)
        """, (table_name, started_str, ended_str, int(seconds), int(guests)))
        conn.commit()
    finally:
        conn.close()


def get_snapshots(minutes=5, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        limit = max(10, int(minutes * 12))  # ~1 row every 5 seconds = 12 per minute
        rows = conn.execute("""
            SELECT id, timestamp, occupied_tables, guests
            FROM snapshots
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in reversed(rows)]
    finally:
        conn.close()


def get_recent_visits(limit=50, db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        rows = conn.execute("""
            SELECT id, table_name, started, ended, seconds, guests
            FROM visits
            ORDER BY id DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_table_aggregated_stats(db_path=DEFAULT_DB_PATH):
    """
    Aggregates table stats as shown in Image 2 & 3:
    TABLE | VISITS | AVG TIME | LONGEST | AVG GUESTS
    """
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        rows = conn.execute("""
            SELECT
                table_name,
                COUNT(*) as visits,
                ROUND(AVG(seconds)) as avg_time,
                MAX(seconds) as longest,
                ROUND(AVG(guests)) as avg_guests
            FROM visits
            GROUP BY table_name
            ORDER BY table_name ASC
        """).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def get_db_counts(db_path=DEFAULT_DB_PATH):
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        total_visits = conn.execute("SELECT COUNT(*) FROM visits").fetchone()[0]
        total_snapshots = conn.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        return {
            "visits": total_visits,
            "snapshots": total_snapshots
        }
    finally:
        conn.close()
