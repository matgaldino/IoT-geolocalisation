import requests
import csv
import time
import os
from dotenv import load_dotenv

# === CHARGER LES VARIABLES DU FICHIER .ENV ===
load_dotenv()

WIGLE_USER = os.getenv("WIGLE_API_NAME")       # Nom d'utilisateur WiGLE
WIGLE_API_KEY = os.getenv("WIGLE_API_KEY")     # Clé API WiGLE

if not WIGLE_USER or not WIGLE_API_KEY:
    print("ERREUR : Les clés WiGLE ne sont pas définies dans le fichier .env")
    exit(1)

# === CONFIGURATION ===

LAT_MIN = 48.8447
LAT_MAX = 48.8486
LON_MIN = 2.3481
LON_MAX = 2.3631

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, 'Data')

MIN_LASTUPDT = "20230101000000"   # Réseaux mis à jour >= 2023
OUTPUT_CSV = os.path.join(DATA_DIR, "wigle.csv")
MAX_PAGES = 10  # Maximum 10 pages

# === FONCTION POUR INTERROGER L’API WIGLE ===
def search_wigle(lat1, lat2, lon1, lon2, search_after=None):
    url = "https://api.wigle.net/api/v2/network/search"
    params = {
        "latrange1": lat1,
        "latrange2": lat2,
        "longrange1": lon1,
        "longrange2": lon2,
        "resultsPerPage": 100,
        "lastupdt": MIN_LASTUPDT,
        "type": "WIFI"
    }

    if search_after:
        params["searchAfter"] = search_after

    response = requests.get(
        url,
        auth=(WIGLE_USER, WIGLE_API_KEY),
        params=params
    )

    if response.status_code == 429:
        print("Limite quotidienne atteinte (HTTP 429). Réessaie demain.")
        return None

    if response.status_code != 200:
        print("Erreur:", response.status_code, response.text)
        return None

    return response.json()

# === EXÉCUTION PRINCIPALE ===
def main():
    print("Début de la collecte depuis WiGLE...")
    all_results = []
    search_after = None
    pages = 0

    while pages < MAX_PAGES:
        data = search_wigle(LAT_MIN, LAT_MAX, LON_MIN, LON_MAX, search_after)

        if not data or not data.get("success"):
            print("Erreur API ou pas de données.")
            break

        results = data.get("results", [])
        print(f"Page {pages+1} : {len(results)} résultats récupérés")

        if len(results) == 0:
            break

        # Ajout des résultats tels quels
        all_results.extend(results)

        search_after = data.get("searchAfter")
        if not search_after:
            print("Aucune page supplémentaire. Fin.")
            break

        pages += 1
        time.sleep(1)

    # === SAUVEGARDE CSV ===
    with open(OUTPUT_CSV, "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)

        # NOUVELLES COLONNES DEMANDÉES
        writer.writerow([
            "BSSID",
            "SSID",
            "Latitude",
            "Longitude",
            "Dernière observation (lasttime)",
            "Dernière mise à jour (lastupdt)",
            "QoS"
        ])

        for net in all_results:
            writer.writerow([
                net.get("netid", ""),      # BSSID
                net.get("ssid", ""),       # SSID
                net.get("trilat", ""),     # Latitude
                net.get("trilong", ""),    # Longitude
                net.get("lasttime", ""),   # Dernière observation
                net.get("lastupdt", ""),   # Dernière mise à jour interne
                net.get("qos", "")         # Qualité de localisation
            ])

    print(f"\nDonnées sauvegardées dans : {OUTPUT_CSV}")
    print(f"Réseaux récupérés : {len(all_results)}")

if __name__ == "__main__":
    main()
