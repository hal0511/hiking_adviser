# =============================================================================
# dashboard/utils/geo.py
# 地理計算ユーティリティ。
# =============================================================================

import math


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """2点間の距離をkm単位で返す（ハバーサイン公式）"""
    R = 6371  # 地球の半径(km)
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def sort_by_distance(mountains: list[dict], center_name: str) -> list[dict]:
    """
    選択山を先頭（distance_km=0）に、残りを距離順で続けて返す（最大5山）。
    元のdictを変更しないよう各要素をコピーする。
    """
    center = next((m for m in mountains if m["mountain_name"] == center_name), None)
    if center is None:
        return [dict(m) for m in mountains[:5]]

    clat, clon = float(center["latitude"]), float(center["longitude"])

    result = []
    for m in mountains:
        d = dict(m)
        if m["mountain_name"] == center_name:
            d["distance_km"] = 0.0
        else:
            d["distance_km"] = haversine(clat, clon, float(m["latitude"]), float(m["longitude"]))
        result.append(d)

    result.sort(key=lambda m: m["distance_km"])
    return result[:5]  # 選択山(0km) + 近隣4山
