"""Open-Meteo GloFAS (Global Flood Awareness System) クライアント。

Copernicus GloFAS の河川流量データを Open-Meteo 経由で取得する。
無料・認証不要・座標ベース。

API: https://flood-api.open-meteo.com/v1/flood
解像度: ~5km グリッド

ThinkHazard! の静的リスクレベルを河川流量で補正するために使用。
流量が低い地点は ThinkHazard が high でも引き下げる (安全側の調整)。
"""
from __future__ import annotations

import logging

import httpx
from cachetools import TTLCache

logger = logging.getLogger(__name__)

_API_URL = "https://flood-api.open-meteo.com/v1/flood"
_TIMEOUT = 8.0

# 座標 (小数1桁) → peak discharge をキャッシュ (TTL 24時間)
_cache: TTLCache[str, float | None] = TTLCache(maxsize=500, ttl=86400)


async def get_peak_discharge(lat: float, lon: float) -> float | None:
    """過去1年の最大河川流量 (m³/s) を取得する。

    Args:
        lat: 緯度 (WGS84)。
        lon: 経度 (WGS84)。

    Returns:
        最大流量 (m³/s) または None (河川なし / エラー時)。
    """
    cache_key = f"{lat:.1f},{lon:.1f}"
    if cache_key in _cache:
        return _cache[cache_key]

    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(
                _API_URL,
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "daily": "river_discharge_max",
                    "past_days": 365,
                },
            )
            resp.raise_for_status()
            data = resp.json()
    except Exception as e:
        logger.warning("GloFAS 取得失敗: lat=%s, lon=%s: %s", lat, lon, e)
        return None

    values = data.get("daily", {}).get("river_discharge_max", [])
    valid = [v for v in values if v is not None]

    if not valid:
        _cache[cache_key] = None
        return None

    peak = max(valid)
    _cache[cache_key] = peak
    return peak


def adjust_risk(thinkhazard_level: str, peak_discharge: float | None) -> str:
    """GloFAS の河川流量で ThinkHazard のリスクレベルを補正する。

    ThinkHazard が high でも実際の河川流量が小さい場合は引き下げ、
    非常に大きい場合は very_high に引き上げる。

    4段階分類:
        peak >= 500 m³/s → very_high (大河沿い・極めて高い)
        peak >= 100 m³/s → high (主要河川沿い)
        peak >= 20 m³/s  → medium (中小河川)
        peak < 20 m³/s   → low (河川なし・小流量)
        None (データなし) → ThinkHazard のまま

    Args:
        thinkhazard_level: ThinkHazard のリスクレベル。
        peak_discharge: 過去1年の最大流量 (m³/s)。None なら補正しない。

    Returns:
        補正後のリスクレベル ("very_high" | "high" | "medium" | "low")。
    """
    if peak_discharge is None:
        return thinkhazard_level

    # GloFAS 流量ベースで 4 段階に分類
    if peak_discharge >= 500:
        return "very_high"

    if peak_discharge >= 100:
        return "high"

    if peak_discharge >= 20:
        return "medium"

    return "low"
