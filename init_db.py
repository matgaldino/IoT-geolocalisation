import csv
import sqlite3
from Codes.database import init_db, DB_NAME


def import_csv_to_db(csv_file):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    inserted = 0
    skipped = 0
    invalid = 0

    with open(csv_file, newline='', encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:
            bssid = row["MAC"].strip().upper()
            ssid = row["SSID"].strip() if row["SSID"] else None
            lat_raw = row["Latitude"].strip()
            lon_raw = row["Longitude"].strip()

            # 🔒 Proteção: pular linhas sem lat/lon
            if not lat_raw or not lon_raw:
                invalid += 1
                continue

            try:
                lat = float(lat_raw)
                lon = float(lon_raw)
            except ValueError:
                invalid += 1
                continue

            try:
                c.execute("""
                    INSERT INTO wifi_access_points (bssid, ssid, latitude, longitude)
                    VALUES (?, ?, ?, ?)
                """, (bssid, ssid, lat, lon))
                inserted += 1
            except sqlite3.IntegrityError:
                skipped += 1

    conn.commit()
    conn.close()

    print(f"Import finished:")
    print(f"  {inserted} inserted")
    print(f"  {skipped} skipped (duplicates)")
    print(f"  {invalid} skipped (invalid lat/lon)")



if __name__ == "__main__":
    print("Initializing database...")
    init_db()

    print("Importing CSV...")
    import_csv_to_db("dbrt.csv")

    print("Done.")
