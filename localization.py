from typing import List, Tuple, Optional

def estimate_position_weighted_centroid(points: List[Tuple[float, float, int]]) -> Optional[Tuple[float, float]]:
    if not points:
        return None

    sum_w = 0.0
    sum_lat = 0.0
    sum_lon = 0.0

    for lat, lon, rssi in points:
        w0 = max(1, int(rssi) + 100)
        w = w0 * w0
        sum_w += w
        sum_lat += lat * w
        sum_lon += lon * w

    if sum_w == 0:
        return None

    return (sum_lat / sum_w, sum_lon / sum_w)
