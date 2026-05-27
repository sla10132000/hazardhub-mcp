"""ハザードレポートユースケース — 複数ハザード情報を集約してレポートを生成する。"""
from __future__ import annotations

from core.backend.interfaces.hazard import HazardAdapter


class HazardReportUseCase:
    """ハザードレポートユースケース。

    HazardAdapter を受け取り、指定座標のハザード情報を集約する。
    """

    def __init__(self, hazard_adapter: HazardAdapter) -> None:
        self._adapter = hazard_adapter

    async def fetch_all(self, lat: float, lon: float) -> dict:
        """全ハザード情報を取得してリスクサマリーを生成する。

        Args:
            lat: 緯度。
            lon: 経度。

        Returns:
            {
                "flood_risk": dict,
                "landslide_risk": dict,
                "tsunami_risk": dict,
                "ground_risk": dict,
                "risk_summary": dict,
            }
        """
        flood = await self._adapter.get_flood_risk(lat, lon)
        landslide = await self._adapter.get_landslide_risk(lat, lon)
        tsunami = await self._adapter.get_tsunami_risk(lat, lon)
        ground = await self._adapter.get_ground_risk(lat, lon)

        summary = _build_risk_summary(flood, landslide, tsunami, ground)

        return {
            "flood_risk": flood,
            "landslide_risk": landslide,
            "tsunami_risk": tsunami,
            "ground_risk": ground,
            "risk_summary": summary,
        }


def _build_risk_summary(
    flood: dict,
    landslide: dict,
    tsunami: dict,
    ground: dict,
) -> dict:
    """個別リスクから総合リスクサマリーを生成する。"""
    levels_map = {
        "flood": flood.get("level", "unknown"),
        "landslide": landslide.get("level", "unknown"),
        "tsunami": tsunami.get("level", "unknown"),
        "ground": ground.get("level", "unknown"),
    }

    unavailable_count = sum(1 for v in [flood, landslide, tsunami, ground] if not v.get("available", True))
    has_partial_data = unavailable_count > 0

    priority = ["high", "medium", "low", "unknown"]
    overall_level = "unknown"
    for level in priority:
        if level in levels_map.values():
            overall_level = level
            break

    return {
        "overall_level": overall_level,
        "levels": levels_map,
        "unavailable_count": unavailable_count,
        "has_partial_data": has_partial_data,
        "disclaimer": (
            "本情報はハザードマップ等の公開データに基づく参考情報です。"
            "実際のリスク評価には現地調査および専門家の判断が必要です。"
        ),
    }
