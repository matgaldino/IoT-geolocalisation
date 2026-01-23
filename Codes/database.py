import sqlite3
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "Data" / "location.db"
DB_NAME = str(DB_PATH)


def get_connection():
    return sqlite3.connect(DB_NAME)


def insert_uplink(timestamp: str) -> int:
    conn = get_connection()
    c = conn.cursor()
    c.execute("INSERT INTO uplinks (timestamp) VALUES (?)", (timestamp,))
    uplink_id = c.lastrowid
    conn.commit()
    conn.close()
    return uplink_id


def insert_wifi_readings(uplink_id: int, wifi_list: List[Dict[str, Any]]) -> int:
    conn = get_connection()
    c = conn.cursor()
    count = 0

    for entry in wifi_list:
        bssid = entry.get("bssid")
        rssi = entry.get("rssi")
        if not bssid or rssi is None:
            continue

        c.execute(
            "INSERT INTO wifi_readings (uplink_id, bssid, rssi) VALUES (?, ?, ?)",
            (uplink_id, str(bssid).upper(), int(rssi)),
        )
        count += 1

    conn.commit()
    conn.close()
    return count


def fetch_points_for_uplink(uplink_id: int) -> List[Tuple[float, float, int]]:
    """
    Retorna lista (lat, lon, rssi) para as leituras do uplink que existirem na base wifi_access_points.
    """
    conn = get_connection()
    c = conn.cursor()

    rows = c.execute("""
        SELECT ap.latitude, ap.longitude, r.rssi
        FROM wifi_readings r
        JOIN wifi_access_points ap ON ap.bssid = r.bssid
        WHERE r.uplink_id = ?
    """, (uplink_id,)).fetchall()

    conn.close()
    return [(float(lat), float(lon), int(rssi)) for (lat, lon, rssi) in rows]


def insert_position(uplink_id: int, lat: float, lon: float, created_at: str) -> int:
    conn = get_connection()
    c = conn.cursor()
    c.execute("""
        INSERT INTO positions (uplink_id, estimated_lat, estimated_lon, created_at)
        VALUES (?, ?, ?, ?)
    """, (uplink_id, float(lat), float(lon), created_at))
    pos_id = c.lastrowid
    conn.commit()
    conn.close()
    return pos_id


def get_latest_position() -> Optional[dict]:
    conn = get_connection()
    c = conn.cursor()
    row = c.execute("""
        SELECT p.id, p.uplink_id, u.timestamp, p.estimated_lat, p.estimated_lon
        FROM positions p
        JOIN uplinks u ON u.id = p.uplink_id
        ORDER BY p.id DESC
        LIMIT 1
    """).fetchone()
    conn.close()

    if not row:
        return None

    return {
        "position_id": row[0],
        "uplink_id": row[1],
        "timestamp": row[2],  # timestamp do TTN (A)
        "lat": row[3],
        "lon": row[4],
    }


def get_positions_between(start: str, end: str) -> List[dict]:
    """
    start/end em ISO-8601 UTC string (igual TTN).
    """
    conn = get_connection()
    c = conn.cursor()
    rows = c.execute("""
        SELECT p.id, p.uplink_id, u.timestamp, p.estimated_lat, p.estimated_lon
        FROM positions p
        JOIN uplinks u ON u.id = p.uplink_id
        WHERE u.timestamp >= ? AND u.timestamp <= ?
        ORDER BY u.timestamp ASC
    """, (start, end)).fetchall()
    conn.close()

    return [
        {"position_id": r[0], "uplink_id": r[1], "timestamp": r[2], "lat": r[3], "lon": r[4]}
        for r in rows
    ]

def init_db():
    conn = get_connection()
    c = conn.cursor()

    # Base WiFi (do CSV)
    c.execute("""
        CREATE TABLE IF NOT EXISTS wifi_access_points (
            bssid TEXT PRIMARY KEY,
            ssid TEXT,
            latitude REAL,
            longitude REAL
        )
    """)

    # Uplinks (eventos)
    c.execute("""
        CREATE TABLE IF NOT EXISTS uplinks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME
        )
    """)

    # Leituras WiFi (fingerprint)
    c.execute("""
        CREATE TABLE IF NOT EXISTS wifi_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uplink_id INTEGER,
            bssid TEXT,
            rssi INTEGER,
            FOREIGN KEY (uplink_id) REFERENCES uplinks(id)
        )
    """)

    # Posições estimadas
    c.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            uplink_id INTEGER,
            estimated_lat REAL,
            estimated_lon REAL,
            created_at DATETIME,
            FOREIGN KEY (uplink_id) REFERENCES uplinks(id)
        )
    """)

    conn.commit()
    conn.close()
