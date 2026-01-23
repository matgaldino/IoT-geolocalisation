from fastapi import FastAPI, Request, Query
from fastapi.responses import HTMLResponse
from pathlib import Path
from datetime import datetime, timezone

from Codes.database import (
    init_db,
    insert_uplink,
    insert_wifi_readings,
    fetch_points_for_uplink,
    insert_position,
    get_latest_position,
    get_positions_between,
)
from Codes.localization import estimate_position_weighted_centroid

app = FastAPI()
init_db()

# Define base directory
BASE_DIR = Path(__file__).resolve().parent


@app.get("/")
def root():
    return {"status": "ok", "message": "Serveur en ligne"}


@app.get("/map", response_class=HTMLResponse)
def map_page():
    html = (BASE_DIR / "Codes" / "map.html").read_text(encoding="utf-8")
    return HTMLResponse(content=html)


@app.post("/ttn/uplink")
async def ttn_uplink(request: Request):
    data = await request.json()

    # Timestamp TTN (UTC)
    timestamp = data.get("received_at")
    if not timestamp:
        timestamp = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")

    wifi_list = (
        data.get("uplink_message", {})
            .get("decoded_payload", {})
            .get("wifi", [])
    )

    if not wifi_list:
        return {"status": "ignored", "reason": "pas de données WiFi"}

    # 1) sauvegarde uplink + lectures
    uplink_id = insert_uplink(timestamp)
    saved_readings = insert_wifi_readings(uplink_id, wifi_list)

    # 2) points qui matchent la base
    points = fetch_points_for_uplink(uplink_id)

    # 3) estimation position
    est = estimate_position_weighted_centroid(points)

    pos_id = None
    if est is not None:
        lat, lon = est
        created_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        pos_id = insert_position(uplink_id, lat, lon, created_at)

    return {
        "status": "ok",
        "uplink_id": uplink_id,
        "reseaux_recus": len(wifi_list),
        "lectures_sauvegardees": saved_readings,
        "matches_dans_base": len(points),
        "position_id": pos_id,
    }


@app.get("/positions/latest")
def positions_latest():
    latest = get_latest_position()
    if not latest:
        return {"status": "empty", "message": "Aucune position disponible"}
    return {"status": "ok", "data": latest}


@app.get("/positions")
def positions(
    start: str = Query(..., description="Timestamp ISO UTC, ex: 2026-01-12T15:00:00Z"),
    end: str = Query(..., description="Timestamp ISO UTC, ex: 2026-01-12T16:00:00Z"),
):
    data = get_positions_between(start, end)
    return {"status": "ok", "count": len(data), "data": data}