import sqlite3

from Codes.database import DB_NAME

conn = sqlite3.connect(DB_NAME)
c = conn.cursor()

print("positions:", c.execute("SELECT COUNT(*) FROM positions").fetchone()[0])
print("última posição:", c.execute("""
  SELECT p.id, p.uplink_id, u.timestamp, p.estimated_lat, p.estimated_lon
  FROM positions p JOIN uplinks u ON u.id = p.uplink_id
  ORDER BY p.id DESC LIMIT 1
""").fetchone())

conn.close()
