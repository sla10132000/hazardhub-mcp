"""ThinkHazard! ベース HazardAdapter。

全対応国共通の HazardAdapter 基底クラス。
サブクラスは `_COUNTRY` クラス変数に国コードを指定するだけで動作する。
逆ジオコーディングで行政区分名を取得し、admin2 レベルのリスクを返す。

津波リスクは標高・海岸距離で補正する (ThinkHazard! は行政区画単位のため
内陸高地でも HIGH になる問題を緩和。インドネシア・フィリピン共通)。

Usage:
    class IdThinkHazardAdapter(ThinkHazardHazardAdapter):
        _COUNTRY = "id"

    class PhThinkHazardAdapter(ThinkHazardHazardAdapter):
        _COUNTRY = "ph"
"""
from __future__ import annotations

import logging

from cachetools import TTLCache

from core.backend.interfaces.hazard import HazardAdapter
from core.backend.sources import elevation, glofas, locationiq, thinkhazard
from core.backend.types.hazard import RiskLevel

logger = logging.getLogger(__name__)

_SOURCE = "ThinkHazard! (GFDRR/World Bank)"

# 座標 → (admin1, admin2) をキャッシュ (TTL 1時間、同一リクエスト内の重複呼び出し防止)
_admin_cache: TTLCache[str, tuple[str | None, str | None]] = TTLCache(maxsize=500, ttl=3600)


def _level_to_risk(level: str) -> RiskLevel:
    return {
        "high":    RiskLevel.HIGH,
        "medium":  RiskLevel.MEDIUM,
        "low":     RiskLevel.LOW,
        "unknown": RiskLevel.UNKNOWN,
    }.get(level, RiskLevel.UNKNOWN)


class ThinkHazardHazardAdapter(HazardAdapter):
    """ThinkHazard! を使う汎用 HazardAdapter 基底クラス。

    サブクラスで `_COUNTRY` クラス変数 (2文字の国コード) を指定すること。
    座標から逆ジオコーディングで admin1/admin2 名を取得し、
    ThinkHazard! の行政区分レベルでリスクを返す。
    """

    _COUNTRY: str  # サブクラスで定義

    # ThinkHazard の行政区分名は現地語。reverse geocode の言語を合わせる。
    _LANG_MAP: dict[str, str] = {
        "id": "id", "ph": "en", "vn": "vi", "th": "th",
        "my": "ms", "kh": "km", "mm": "my",
    }

    async def _get_admin(self, lat: float, lon: float) -> tuple[str | None, str | None]:
        """逆ジオコーディングで admin1/admin2 名を取得する (現地語、キャッシュ付き)。"""
        cache_key = f"{self._COUNTRY}|{lat:.4f}|{lon:.4f}"
        if cache_key in _admin_cache:
            return _admin_cache[cache_key]

        try:
            lang = self._LANG_MAP.get(self._COUNTRY)
            geo = await locationiq.reverse_geocode(lat, lon, language=lang)
            result = (geo.get("admin1"), geo.get("admin2"))
        except Exception as e:
            logger.debug("reverse geocode failed for ThinkHazard: %s", e)
            result = (None, None)

        _admin_cache[cache_key] = result
        return result

    async def _get(self, hazard_type: str, lat: float, lon: float) -> dict:
        admin1, admin2 = await self._get_admin(lat, lon)
        level = await thinkhazard.get_risk(
            self._COUNTRY, hazard_type, admin2=admin2, admin1=admin1,
        )
        rl = _level_to_risk(level)
        return {
            "level": rl.value,
            "source": _SOURCE,
            "available": rl != RiskLevel.UNKNOWN,
        }

    async def get_flood_risk(self, lat: float, lon: float) -> dict:
        result = await self._get("flood", lat, lon)
        # GloFAS 河川流量で 4 段階に補正
        try:
            peak = await glofas.get_peak_discharge(lat, lon)
            adjusted = glofas.adjust_risk(result["level"], peak)
            if adjusted != result["level"]:
                result["level"] = adjusted
                result["available"] = adjusted not in ("unknown",)
        except Exception as e:
            logger.debug("GloFAS 補正スキップ: %s", e)
        return result

    async def get_landslide_risk(self, lat: float, lon: float) -> dict:
        return await self._get("landslide", lat, lon)

    async def get_tsunami_risk(self, lat: float, lon: float) -> dict:
        result = await self._get("tsunami", lat, lon)
        if not result.get("available") or result["level"] == "low":
            return result

        # 標高・海岸距離で津波リスクを補正 (安全側: 引き下げのみ)
        try:
            elev = await elevation.get_elevation(lat, lon)
            if elev is not None:
                if elev >= 100:
                    # 標高 100m 以上 → 津波リスクなし
                    result["level"] = "low"
                    logger.debug("tsunami risk → low (elevation %.0fm)", elev)
                elif elev >= 30:
                    # 標高 30m 以上 → LOW に制限
                    result["level"] = "low"
                    logger.debug("tsunami risk → low (elevation %.0fm)", elev)
                elif elev >= 10:
                    # 標高 10m 以上 → 海岸距離も確認
                    coast_km = await elevation.estimate_min_coast_distance_km(lat, lon)
                    if coast_km is not None and coast_km > 5.0:
                        result["level"] = "low"
                        logger.debug(
                            "tsunami risk → low (elevation %.0fm, coast ~%.0fkm)",
                            elev, coast_km,
                        )
                    else:
                        # 海岸から近い場合は medium に制限
                        if result["level"] == "high":
                            result["level"] = "medium"
                            logger.debug(
                                "tsunami risk high → medium (elevation %.0fm)", elev,
                            )
        except Exception as e:
            logger.debug("tsunami elevation adjustment skipped: %s", e)
        return result

    async def get_ground_risk(self, lat: float, lon: float) -> dict:
        return await self._get("ground", lat, lon)
