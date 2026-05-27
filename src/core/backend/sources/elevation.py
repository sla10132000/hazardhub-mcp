"""Open-Meteo Elevation API クライアント。

座標の標高 (m) を取得する。無料・認証不要。
複数座標の一括取得にも対応。

API: https://api.open-meteo.com/v1/elevation
解像度: ~90m (Copernicus DEM)

津波リスク補正に使用:
- 標高が高い地点は津波リスクを引き下げる
- 周辺の標高サンプリングで海岸距離を推定する
"""
from __future__ import annotations

import logging
import math

import httpx
from cachetools import TTLCache

logger = logging.getLogger(__name__)

_API_URL = "https://api.open-meteo.com/v1/elevation"
_TIMEOUT = 5.0

# 座標 (小数2桁) → 標高 (m) をキャッシュ (TTL 24時間)
_cache: TTLCache[str, float | None] = TTLCache(maxsize=1000, ttl=86400)


async def get_elevation(lat: float, lon: float) -> float | None:
    """指定座標の標高 (m) を取得する。

    Returns:
        標高 (m)。取得失敗時は None。
    """
    cache_key = f"{lat:.2f}|{lon:.2f}"
    if cache_key in _cache:
        return _cache[cache_key]

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                _API_URL,
                params={"latitude": lat, "longitude": lon},
            )
            resp.raise_for_status()
            data = resp.json()

        elev = data.get("elevation", [None])[0]
        if elev is not None:
            elev = float(elev)
        _cache[cache_key] = elev
        return elev
    except Exception as e:
        logger.debug("elevation API failed: %s", e)
        return None


async def get_elevations(
    lats: list[float], lons: list[float],
) -> list[float | None]:
    """複数座標の標高を一括取得する。

    Open-Meteo はカンマ区切りで複数座標を受け付ける。
    """
    if not lats:
        return []

    # キャッシュチェック
    results: list[float | None] = []
    uncached_indices: list[int] = []
    for i, (la, lo) in enumerate(zip(lats, lons)):
        key = f"{la:.2f}|{lo:.2f}"
        if key in _cache:
            results.append(_cache[key])
        else:
            results.append(None)
            uncached_indices.append(i)

    if not uncached_indices:
        return results

    try:
        lat_str = ",".join(f"{lats[i]:.4f}" for i in uncached_indices)
        lon_str = ",".join(f"{lons[i]:.4f}" for i in uncached_indices)

        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                _API_URL,
                params={"latitude": lat_str, "longitude": lon_str},
            )
            resp.raise_for_status()
            data = resp.json()

        elevations = data.get("elevation", [])
        for j, idx in enumerate(uncached_indices):
            if j < len(elevations) and elevations[j] is not None:
                elev = float(elevations[j])
                results[idx] = elev
                key = f"{lats[idx]:.2f}|{lons[idx]:.2f}"
                _cache[key] = elev
    except Exception as e:
        logger.debug("bulk elevation API failed: %s", e)

    return results


def _offset_point(
    lat: float, lon: float, bearing_deg: float, distance_km: float,
) -> tuple[float, float]:
    """座標から指定方位・距離だけオフセットした座標を返す。"""
    R = 6371.0  # Earth radius km
    d = distance_km / R
    brng = math.radians(bearing_deg)
    lat1 = math.radians(lat)
    lon1 = math.radians(lon)

    lat2 = math.asin(
        math.sin(lat1) * math.cos(d)
        + math.cos(lat1) * math.sin(d) * math.cos(brng)
    )
    lon2 = lon1 + math.atan2(
        math.sin(brng) * math.sin(d) * math.cos(lat1),
        math.cos(d) - math.sin(lat1) * math.sin(lat2),
    )
    return math.degrees(lat2), math.degrees(lon2)


async def estimate_min_coast_distance_km(
    lat: float, lon: float,
) -> float | None:
    """周辺の標高サンプリングで海岸までの最小距離を推定する。

    8 方位 × 3 距離 (2km, 5km, 10km) の合計 24 点をサンプリング。
    標高 < 5m の点が見つかった場合、その距離を海岸距離の近似値とする。
    すべての点が 5m 以上の場合、10km 超と推定。

    Returns:
        推定海岸距離 (km)。取得失敗時は None。
    """
    bearings = [0, 45, 90, 135, 180, 225, 270, 315]
    distances = [2.0, 5.0, 10.0]

    sample_lats: list[float] = []
    sample_lons: list[float] = []
    sample_dists: list[float] = []

    for d in distances:
        for b in bearings:
            p_lat, p_lon = _offset_point(lat, lon, b, d)
            sample_lats.append(p_lat)
            sample_lons.append(p_lon)
            sample_dists.append(d)

    elevations = await get_elevations(sample_lats, sample_lons)

    # 標高 < 5m の最も近い点を探す
    min_dist = None
    for elev, dist in zip(elevations, sample_dists):
        if elev is not None and elev < 5.0:
            if min_dist is None or dist < min_dist:
                min_dist = dist

    if min_dist is not None:
        return min_dist

    # すべて 5m 以上 → 10km 超
    valid_count = sum(1 for e in elevations if e is not None)
    if valid_count < 8:
        return None  # データ不足

    return 15.0  # 10km 超の概算値
