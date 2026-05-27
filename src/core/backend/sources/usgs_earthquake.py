"""USGS FDSN Earthquake Catalog API クライアント。

指定 lat/lon の周辺 N km の過去地震履歴からリスクレベルを分類する。

API: https://earthquake.usgs.gov/fdsnws/event/1/query
認証: 不要
"""
from __future__ import annotations

import logging
import math
from datetime import datetime, timezone, timedelta

import httpx
from cachetools import TTLCache

logger = logging.getLogger(__name__)

_BASE_URL = "https://earthquake.usgs.gov/fdsnws/event/1/query"
_TIMEOUT = 8.0
_CACHE: TTLCache = TTLCache(maxsize=512, ttl=3600)

# デフォルト設定
DEFAULT_RADIUS_KM = 150
DEFAULT_MIN_MAG = 4.0
DEFAULT_YEARS = 10


def _cache_key(lat: float, lon: float, radius_km: int) -> str:
    # 0.5度グリッドに丸めてキャッシュ効率を上げる
    lat_r = round(lat * 2) / 2
    lon_r = round(lon * 2) / 2
    return f"{lat_r},{lon_r},{radius_km}"


def _classify(count: int, max_mag: float | None) -> str:
    """イベント数・最大マグニチュードからリスクレベルを分類する。

    基準:
        M >= 6.0 が1件以上   → high
        M >= 5.0 が1件以上   → high
        M >= 4.5 が5件以上   → high
        M >= 4.0 が20件以上  → medium
        M >= 4.0 が1件以上   → low
        0件                   → low (地震なし ≠ unknown)
    """
    if max_mag is None:
        return "low"
    if max_mag >= 5.0:
        return "high"
    if max_mag >= 4.5 and count >= 5:
        return "high"
    if count >= 20:
        return "medium"
    if count >= 1:
        return "low"
    return "low"


async def get_earthquake_risk(
    lat: float,
    lon: float,
    radius_km: int = DEFAULT_RADIUS_KM,
) -> dict:
    """指定座標周辺の地震リスクレベルを返す。

    Returns:
        {
            "level": "low" | "medium" | "high" | "unknown",
            "source": str,
            "available": bool,
            "count": int,
            "max_magnitude": float | None,
        }
    """
    key = _cache_key(lat, lon, radius_km)
    if key in _CACHE:
        return _CACHE[key]

    starttime = (datetime.now(timezone.utc) - timedelta(days=365 * DEFAULT_YEARS)).strftime("%Y-%m-%d")

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                _BASE_URL,
                params={
                    "format": "geojson",
                    "latitude": lat,
                    "longitude": lon,
                    "maxradiuskm": radius_km,
                    "minmagnitude": DEFAULT_MIN_MAG,
                    "starttime": starttime,
                    "orderby": "magnitude",
                },
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:
        logger.warning(f"USGS earthquake API エラー: lat={lat}, lon={lon}: {e}")
        result = {"level": "unknown", "source": "USGS FDSN", "available": False, "count": 0, "max_magnitude": None}
        return result

    features = data.get("features", [])
    count = len(features)
    mags = [f["properties"]["mag"] for f in features if f["properties"].get("mag")]
    max_mag = max(mags) if mags else None

    level = _classify(count, max_mag)
    result = {
        "level": level,
        "source": "USGS FDSN Earthquake Catalog",
        "available": True,
        "count": count,
        "max_magnitude": max_mag,
    }
    _CACHE[key] = result
    return result
