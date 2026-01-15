import csv
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_CSV = BASE_DIR / "Data" / "wigle_paris.csv"  # Dirty CSV
OUTPUT_CSV = BASE_DIR / "Data" / "wigle_paris_clean.csv"  # Final cleaned CSV

MIN_YEAR = 2022  # Only networks seen after 2022


def parse_year(date_str):
    """Extracts the year from a WiGLE date string."""
    if not date_str or date_str.strip() == "":
        return None

    # Try ISO8601: 2023-04-11T09:18:00Z
    try:
        return datetime.fromisoformat(date_str.replace("Z", "")).year
    except:
        pass

    # Try YYYYMMDDhhmmss format
    try:
        return int(date_str[:4])
    except:
        pass

    return None


def is_valid_coordinate(value):
    """Checks whether the coordinate is valid."""
    if not value or value.strip() == "":
        return False

    try:
        num = float(value)
        if num == 0:
            return False
        return True
    except:
        return False


def main():
    print("🔍 Nettoyage du CSV WiGLE...")

    seen_bssid = set()
    cleaned_rows = []

    with open(INPUT_CSV, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)

        for row in reader:

            bssid = row["Adresse MAC (BSSID)"]
            ssid = row["Nom du réseau (SSID)"]
            lat = row["Latitude"]
            lon = row["Longitude"]
            last_seen = row["Dernière détection"]

            # 1. Remove duplicates by BSSID
            if bssid in seen_bssid:
                continue
            seen_bssid.add(bssid)

            # 2. Remove networks without SSID
            if not ssid or ssid.strip() == "" or ssid.lower() == "<hidden>":
                continue

            # 3. Remove networks without valid coordinates
            if not is_valid_coordinate(lat) or not is_valid_coordinate(lon):
                continue

            # 4. Keep only networks seen after 2023
            year = parse_year(last_seen)
            if year is None or year < MIN_YEAR:
                continue

            cleaned_rows.append(row)

    # === SAVE CLEANED CSV ===
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=cleaned_rows[0].keys())
        writer.writeheader()
        writer.writerows(cleaned_rows)

    print("✅ Nettoyage terminé !")
    print(f"📌 Réseaux conservés : {len(cleaned_rows)}")
    print(f"📄 Fichier propre enregistré en : {OUTPUT_CSV}")


if __name__ == "__main__":
    main()
